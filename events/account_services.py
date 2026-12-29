import logging
import secrets
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .errors import Conflict
from .models import EmailOTP, UserProfile

OTP_LIFETIME = timedelta(minutes=5)
User = get_user_model()
logger = logging.getLogger(__name__)


def deliver_code(email: str, otp: str) -> None:
    try:
        delivered = send_mail(
            "Verify your Ahoum email",
            f"Your code is {otp}. It expires in five minutes.",
            settings.DEFAULT_FROM_EMAIL,
            [email],
        )
        if delivered != 1:
            logger.warning("OTP backend did not accept the message")
    except Exception as exc:
        logger.warning("OTP delivery failed (%s)", type(exc).__name__)


def issue_challenge(account: UserProfile, now) -> None:
    challenges = EmailOTP.objects.filter(user_id=account.user_id)
    previous = challenges.order_by("-created_at", "-id").first()
    challenges.filter(consumed_at=None).update(consumed_at=now)
    otp = f"{secrets.randbelow(1_000_000):06d}"
    if previous and check_password(otp, previous.digest):
        otp = f"{(int(otp) + 1 + secrets.randbelow(999_999)) % 1_000_000:06d}"
    EmailOTP.objects.create(
        user_id=account.user_id, digest=make_password(otp), expires_at=now + OTP_LIFETIME
    )
    transaction.on_commit(lambda: deliver_code(account.normalized_email, otp))


def registration_binding(account: UserProfile) -> str:
    return account.user.get_session_auth_hash()


def matches_registration(account: UserProfile, binding: str) -> bool:
    return bool(binding) and secrets.compare_digest(registration_binding(account), binding)


def register(email: str, password: str, role: str) -> UserProfile:
    try:
        with transaction.atomic():
            account = UserProfile.objects.select_for_update().for_email(email).first()
            if account:
                if account.is_email_verified:
                    raise Conflict("Email is already registered.", code="email_already_exists")
                now = timezone.now()
                if EmailOTP.objects.filter(user_id=account.user_id, expires_at__gt=now).exists():
                    raise Conflict(
                        "A registration is pending. Retry after the code expires.",
                        code="registration_pending",
                    )
                user = account.user
                user.set_password(password)
                user.save(update_fields=["password"])
                account.role = role
                account.save(update_fields=["role", "updated_at"])
            else:
                user = User.objects.create_user(
                    username=uuid4().hex, email=email, password=password, is_active=False
                )
                account = UserProfile.objects.create(user=user, normalized_email=email, role=role)
            issue_challenge(account, timezone.now())
    except IntegrityError as exc:
        if (
            getattr(getattr(exc.__cause__, "diag", None), "constraint_name", None)
            == "unique_account_email_ci"
        ):
            raise Conflict(
                "Email registration is already in progress.", code="registration_pending"
            ) from exc
        raise
    return account


@transaction.atomic
def resend(email: str, binding: str) -> None:
    account = (
        UserProfile.objects.select_for_update()
        .for_email(email)
        .filter(is_email_verified=False)
        .first()
    )
    if not account or not matches_registration(account, binding):
        return
    now = timezone.now()
    recent = EmailOTP.objects.filter(
        user_id=account.user_id, created_at__gte=now - timedelta(hours=1)
    )
    if recent.filter(created_at__gt=now - timedelta(seconds=60)).exists():
        return
    if recent.count() >= settings.OTP_RESENDS_PER_HOUR + 1:
        return
    issue_challenge(account, now)


def verify(email: str, otp: str, binding: str) -> None:
    with transaction.atomic():
        account = UserProfile.objects.select_for_update().for_email(email).first()
        if not account or not matches_registration(account, binding):
            raise ValidationError(
                "Continue verification in the signup client, or restart signup after expiry.",
                code="registration_session_required",
            )
        challenge = (
            EmailOTP.objects.filter(user_id=account.user_id).order_by("-created_at", "-id").first()
        )
        if not challenge:
            raise ValidationError("Invalid verification code.", code="invalid_otp")
        now = timezone.now()
        if challenge.consumed_at:
            raise ValidationError("Verification code already used.", code="otp_already_used")
        if challenge.expires_at <= now:
            raise ValidationError("Verification code expired.", code="otp_expired")
        if challenge.attempt_count >= challenge.max_attempts:
            raise ValidationError(
                "Verification attempt limit exceeded.", code="otp_attempts_exceeded"
            )
        valid = check_password(otp, challenge.digest)
        if valid:
            challenge.consumed_at = now
            challenge.save(update_fields=["consumed_at"])
            account.is_email_verified = True
            account.save(update_fields=["is_email_verified", "updated_at"])
            User.objects.filter(pk=account.user_id).update(is_active=True)
        else:
            challenge.attempt_count += 1
            challenge.save(update_fields=["attempt_count"])
    if not valid:
        raise ValidationError("Invalid verification code.", code="invalid_otp")
