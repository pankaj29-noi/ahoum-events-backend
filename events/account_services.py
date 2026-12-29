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

User = get_user_model()
logger = logging.getLogger(__name__)


def deliver_code(email: str, otp: str) -> None:
    try:
        send_mail(
            "Verify your Ahoum email",
            f"Your code is {otp}. It expires in five minutes.",
            settings.DEFAULT_FROM_EMAIL,
            [email],
        )
    except Exception as exc:
        logger.warning("OTP delivery failed (%s)", type(exc).__name__)


def issue_challenge(account: UserProfile, now) -> None:
    EmailOTP.objects.filter(user_id=account.user_id, consumed_at=None).update(consumed_at=now)
    otp = f"{secrets.randbelow(1_000_000):06d}"
    EmailOTP.objects.create(
        user_id=account.user_id, digest=make_password(otp), expires_at=now + timedelta(minutes=5)
    )
    transaction.on_commit(lambda: deliver_code(account.normalized_email, otp))


def register(email: str, password: str, role: str) -> UserProfile:
    try:
        with transaction.atomic():
            if UserProfile.objects.filter(normalized_email=email).exists():
                raise Conflict("Email is already registered.", code="email_already_exists")
            user = User.objects.create_user(
                username=uuid4().hex, email=email, password=password, is_active=False
            )
            account = UserProfile.objects.create(user=user, normalized_email=email, role=role)
            issue_challenge(account, timezone.now())
    except IntegrityError as exc:
        if UserProfile.objects.filter(normalized_email=email).exists():
            raise Conflict("Email is already registered.", code="email_already_exists") from exc
        raise
    return account


@transaction.atomic
def resend(email: str) -> None:
    account = (
        UserProfile.objects.select_for_update()
        .filter(normalized_email=email, is_email_verified=False)
        .first()
    )
    if account is None:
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


def verify(email: str, otp: str) -> None:
    with transaction.atomic():
        account = UserProfile.objects.select_for_update().filter(normalized_email=email).first()
        challenge = (
            EmailOTP.objects.filter(user_id=account.user_id).order_by("-created_at", "-id").first()
            if account
            else None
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
