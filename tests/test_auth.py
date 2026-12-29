import re
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone
from freezegun import freeze_time

from events.models import EmailOTP, UserProfile

pytestmark = pytest.mark.django_db
PASSWORD = "Very-strong-test-419!"


def signup(api, role="Seeker", **extra):
    return api.post(
        "/auth/signup", {"email": "TEST@example.net", "password": PASSWORD, "role": role, **extra}
    )


def get_otp():
    return re.search(r"\b[0-9]{6}\b", mail.outbox[-1].body).group()


@pytest.mark.parametrize("role", ["Seeker", "Facilitator"])
def test_account_lifecycle(api, role, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        assert signup(api, role).status_code == 201
        assert not mail.outbox
    account = UserProfile.objects.get()
    assert account.normalized_email == account.user.email == "test@example.net"
    assert account.role == role
    assert not account.user.is_active
    credentials = {"email": account.normalized_email, "password": PASSWORD}
    assert api.post("/auth/login", credentials).data["code"] == "invalid_credentials"
    assert api.post("/auth/login", {**credentials, "password": "wrong"}).status_code == 401
    challenge = {"email": account.normalized_email, "otp": get_otp()}
    assert EmailOTP.objects.get().digest != challenge["otp"]
    assert api.post("/auth/verify-email", challenge).status_code == 200
    assert api.post("/auth/verify-email", challenge).data["code"] == "registration_session_required"
    login = api.post("/auth/login", credentials)
    assert login.data["user"] == {
        "id": account.user_id,
        "email": account.normalized_email,
        "role": role,
    }
    first = {"refresh": login.data["refresh"]}
    second = api.post("/auth/refresh", first)
    assert second.status_code == 200
    assert api.post("/auth/refresh", first).status_code == 401
    api.credentials(HTTP_AUTHORIZATION="Bearer " + second.data["access"])
    assert api.get("/auth/me").data == login.data["user"]
    assert api.post("/auth/logout", {"refresh": second.data["refresh"]}).status_code == 204
    assert api.post("/auth/refresh", {"refresh": second.data["refresh"]}).status_code == 401
    assert api.get("/auth/me").status_code == 200


@pytest.mark.parametrize(
    "extra",
    [
        {"username": "supplied"},
        {"extra": "supplied"},
        {"email": "not_an_email"},
        {"password": "123"},
        {"role": "Admin"},
    ],
)
def test_signup_rejects_bad_fields(api, extra):
    response = signup(api, **extra)
    assert response.status_code == 400
    assert set(response.data) == {"detail", "code"}
    assert not UserProfile.objects.exists()


def test_duplicates_are_case_insensitive(api):
    assert signup(api).status_code == 201
    assert signup(api, email="test@example.net").data["code"] == "registration_pending"
    assert UserProfile.objects.count() == 1


def test_wrong_attempts_persist_until_expiry_and_resend(api, django_capture_on_commit_callbacks):
    with freeze_time() as clock:
        with django_capture_on_commit_callbacks(execute=True):
            signup(api)
        otp = get_otp()
        email = "test@example.net"
        wrong = "999999" if otp != "999999" else "000000"
        for _ in range(5):
            assert (
                api.post("/auth/verify-email", {"email": email, "otp": wrong}).data["code"]
                == "invalid_otp"
            )
        assert EmailOTP.objects.get().attempt_count == 5
        assert (
            api.post("/auth/verify-email", {"email": email, "otp": otp}).data["code"]
            == "otp_attempts_exceeded"
        )
        assert api.post("/auth/resend-otp", {"email": email}).status_code == 202
        assert EmailOTP.objects.count() == 1
        clock.tick(timedelta(minutes=5))
        assert (
            api.post("/auth/verify-email", {"email": email, "otp": otp}).data["code"]
            == "otp_expired"
        )
        with django_capture_on_commit_callbacks(execute=True):
            assert api.post("/auth/resend-otp", {"email": email}).status_code == 202
        assert EmailOTP.objects.get(
            expires_at__lt=timezone.now() + timedelta(seconds=1)
        ).consumed_at
        assert EmailOTP.objects.count() == 2
        assert api.post("/auth/verify-email", {"email": email, "otp": get_otp()}).status_code == 200


def test_smtp_error_preserves_account_and_resend_recovers(api, django_capture_on_commit_callbacks):
    from unittest.mock import patch

    with freeze_time() as clock:
        with patch("events.account_services.send_mail", side_effect=OSError("SMTP unavailable")):
            with django_capture_on_commit_callbacks(execute=True):
                assert signup(api).status_code == 201
        assert UserProfile.objects.count() == 1
        assert not mail.outbox
        clock.tick(timedelta(seconds=60))
        with django_capture_on_commit_callbacks(execute=True):
            assert api.post("/auth/resend-otp", {"email": "test@example.net"}).status_code == 202
        assert len(mail.outbox) == 1
        assert (
            api.post(
                "/auth/verify-email", {"email": "test@example.net", "otp": get_otp()}
            ).status_code
            == 200
        )


def test_resend_invalidates_old_otp_and_masks_unknown_address(
    api, django_capture_on_commit_callbacks
):
    from unittest.mock import patch

    with freeze_time() as clock:
        with patch("events.account_services.secrets.randbelow", return_value=42):
            with django_capture_on_commit_callbacks(execute=True):
                signup(api)
        assert get_otp() == "000042"
        clock.tick(timedelta(seconds=60))
        with patch("events.account_services.secrets.randbelow", return_value=43):
            with django_capture_on_commit_callbacks(execute=True):
                resend = api.post("/auth/resend-otp", {"email": "test@example.net"})
                unknown = api.post("/auth/resend-otp", {"email": "missing@example.net"})
        assert resend.status_code == unknown.status_code == 202
        assert resend.data == unknown.data
        assert get_otp() == "000043"
        assert (
            api.post("/auth/verify-email", {"email": "test@example.net", "otp": "000042"}).data[
                "code"
            ]
            == "invalid_otp"
        )


def test_logout_rejects_a_different_users_token(api, profile):
    from rest_framework_simplejwt.tokens import RefreshToken

    user, other = profile().user, profile().user
    api.force_authenticate(user)
    assert (
        api.post("/auth/logout", {"refresh": str(RefreshToken.for_user(other))}).status_code == 401
    )
    assert api.post("/auth/logout", {"refresh": "invalid"}).status_code == 401


def test_inactive_account_cannot_log_in_or_refresh(api, profile):
    user = profile().user
    data = {"email": user.email, "password": "Sample-testing-847!"}
    token = api.post("/auth/login", data).data["refresh"]
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert api.post("/auth/login", data).status_code == 401
    assert api.post("/auth/refresh", {"refresh": token}).status_code == 401


def test_verification_requires_original_signup_client(api, django_capture_on_commit_callbacks):
    from rest_framework.test import APIClient

    with django_capture_on_commit_callbacks(execute=True):
        response = signup(api)
    cookie = response.cookies["ahoum_signup"]
    assert cookie["httponly"] and cookie["samesite"] == "Strict"
    data = {"email": "test@example.net", "otp": get_otp()}
    other_client = APIClient()
    response = other_client.post("/auth/verify-email", data)
    assert response.data["code"] == "registration_session_required"
    assert EmailOTP.objects.get().attempt_count == 0
    assert not UserProfile.objects.get().is_email_verified
    assert api.post("/auth/verify-email", data).status_code == 200


def test_expired_signup_can_restart_with_new_credentials(api, django_capture_on_commit_callbacks):
    from rest_framework.test import APIClient

    with freeze_time() as clock:
        with django_capture_on_commit_callbacks(execute=True):
            assert signup(api).status_code == 201
        clock.tick(timedelta(minutes=5))
        new_password = "Replacement-password-321!"
        retry = APIClient()
        data = {"email": "TEST@example.net", "password": new_password, "role": "Facilitator"}
        with django_capture_on_commit_callbacks(execute=True):
            assert retry.post("/auth/signup", data).status_code == 201
        challenge = {"email": "test@example.net", "otp": get_otp()}
        assert (
            api.post("/auth/verify-email", challenge).data["code"]
            == "registration_session_required"
        )
        assert retry.post("/auth/verify-email", challenge).status_code == 200
        assert retry.post("/auth/login", {**data, "role": None}).status_code == 400
        assert (
            retry.post("/auth/login", {"email": data["email"], "password": PASSWORD}).status_code
            == 401
        )
        result = retry.post("/auth/login", {"email": data["email"], "password": new_password})
        assert result.data["user"]["role"] == "Facilitator"
        assert UserProfile.objects.count() == 1


def test_resend_ignores_foreign_client_and_replaces_colliding_code(
    api, django_capture_on_commit_callbacks
):
    from unittest.mock import patch

    from rest_framework.test import APIClient

    with (
        freeze_time() as clock,
        patch("events.account_services.secrets.randbelow", return_value=42),
    ):
        with django_capture_on_commit_callbacks(execute=True):
            signup(api)
        first = get_otp()
        clock.tick(timedelta(seconds=60))
        assert (
            APIClient().post("/auth/resend-otp", {"email": "test@example.net"}).status_code == 202
        )
        assert EmailOTP.objects.count() == 1
        with django_capture_on_commit_callbacks(execute=True):
            api.post("/auth/resend-otp", {"email": "test@example.net"})
        assert get_otp() != first
        assert (
            api.post("/auth/verify-email", {"email": "test@example.net", "otp": first}).data["code"]
            == "invalid_otp"
        )


def test_cookie_free_client_can_verify_with_signed_signup_receipt(
    api, django_capture_on_commit_callbacks
):
    from rest_framework.test import APIClient

    with django_capture_on_commit_callbacks(execute=True):
        signed_up = signup(api)
    assert "no-store" in signed_up["Cache-Control"]
    receipt = signed_up["X-Signup-Receipt"]
    challenge = {"email": "test@example.net", "otp": get_otp()}
    standalone = APIClient()
    rejected = standalone.post("/auth/verify-email", challenge, HTTP_X_SIGNUP_RECEIPT=receipt + "x")
    assert rejected.data["code"] == "registration_session_required"
    assert EmailOTP.objects.get().attempt_count == 0
    assert (
        standalone.post("/auth/verify-email", challenge, HTTP_X_SIGNUP_RECEIPT=receipt).status_code
        == 200
    )
    assert (
        standalone.post("/auth/verify-email", challenge, HTTP_X_SIGNUP_RECEIPT=receipt).data["code"]
        == "otp_already_used"
    )
