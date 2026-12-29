from django.conf import settings
from django.db import models
from django.db.models.functions import Lower


class UserProfileQuerySet(models.QuerySet):
    def for_email(self, normalized_email: str):
        return self.alias(email_key=Lower("normalized_email")).filter(email_key=normalized_email)


class UserProfile(models.Model):
    objects = UserProfileQuerySet.as_manager()

    class Role(models.TextChoices):
        SEEKER = "Seeker"
        FACILITATOR = "Facilitator"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="account"
    )
    normalized_email = models.EmailField()
    role = models.CharField(max_length=11, choices=Role.choices)
    is_email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("normalized_email"), name="unique_account_email_ci")
        ]


class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    language = models.CharField(max_length=80)
    location = models.CharField(max_length=200)
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField(db_index=True)
    capacity = models.PositiveIntegerField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["starts_at", "id"]
        indexes = [
            models.Index(Lower("location"), name="event_location_ci"),
            models.Index(Lower("language"), name="event_language_ci"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(ends_at__gt=models.F("starts_at")), name="event_valid_times"
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__isnull=True) | models.Q(capacity__gt=0),
                name="event_positive_capacity",
            ),
        ]


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ENROLLED = "enrolled"
        CANCELED = "canceled"

    event = models.ForeignKey(
        Event, related_name="enrollments", on_delete=models.CASCADE, db_index=False
    )
    seeker = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, db_index=False)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ENROLLED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    enrolled_at = models.DateTimeField(auto_now_add=True)
    canceled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "seeker"],
                condition=models.Q(status="enrolled"),
                name="one_active_enrollment",
            ),
            models.CheckConstraint(
                condition=models.Q(status="enrolled", canceled_at__isnull=True)
                | models.Q(status="canceled", canceled_at__isnull=False),
                name="enrollment_status_matches_cancellation",
            ),
        ]
        indexes = [
            models.Index(fields=["event", "status"]),
            models.Index(fields=["seeker", "status"]),
        ]


class EmailOTP(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    digest = models.CharField(max_length=128)
    expires_at = models.DateTimeField(db_index=True)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    consumed_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["user", "-created_at"], name="otp_user_recent")]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(consumed_at__isnull=True),
                name="one_current_otp",
            ),
        ]


class Notification(models.Model):
    class Kind(models.TextChoices):
        FOLLOW_UP = "follow_up"
        REMINDER = "reminder"

    class Status(models.TextChoices):
        PENDING = "pending"
        PROCESSING = "processing"
        SENT = "sent"
        FAILED = "failed"
        CANCELED = "canceled"

    enrollment = models.ForeignKey(Enrollment, on_delete=models.CASCADE)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    scheduled_at = models.DateTimeField()
    next_retry_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    claimed_at = models.DateTimeField(null=True)
    sent_at = models.DateTimeField(null=True)
    last_error = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "next_retry_at", "id"], name="notification_due"),
            models.Index(fields=["status", "claimed_at"], name="notification_stale"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["enrollment", "kind"], name="one_notification_per_kind")
        ]
