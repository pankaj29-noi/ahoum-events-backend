from datetime import timedelta

from django.utils import timezone

from .models import Enrollment, Notification

HOUR = timedelta(hours=1)


def schedule_notifications(enrollment: Enrollment) -> None:
    follow_up = enrollment.enrolled_at + HOUR
    reminder = max(enrollment.enrolled_at, enrollment.event.starts_at - HOUR)
    Notification.objects.bulk_create(
        [
            Notification(enrollment=enrollment, kind=kind, scheduled_at=due, next_retry_at=due)
            for kind, due in (
                (Notification.Kind.FOLLOW_UP, follow_up),
                (Notification.Kind.REMINDER, reminder),
            )
        ]
    )


def cancel_notifications(enrollment: Enrollment) -> None:
    Notification.objects.filter(
        enrollment=enrollment,
        status__in=[Notification.Status.PENDING, Notification.Status.PROCESSING],
    ).update(status=Notification.Status.CANCELED, updated_at=timezone.now())


def reschedule_reminders(event) -> None:
    now = timezone.now()
    due = max(now, event.starts_at - HOUR)
    Notification.objects.filter(
        enrollment__event=event,
        enrollment__status=Enrollment.Status.ENROLLED,
        kind=Notification.Kind.REMINDER,
        status__in=[Notification.Status.PENDING, Notification.Status.PROCESSING],
    ).update(
        status=Notification.Status.PENDING,
        scheduled_at=due,
        next_retry_at=due,
        claimed_at=None,
        updated_at=now,
    )
