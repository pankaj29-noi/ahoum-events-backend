from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Enrollment, Notification
from .permissions import verified_profile

MAX_ATTEMPTS = 5
LEASE = timedelta(minutes=10)


@transaction.atomic
def claim_job(now):
    job = (
        Notification.objects.select_for_update(skip_locked=True)
        .filter(
            status=Notification.Status.PENDING,
            next_retry_at__lte=now,
        )
        .order_by("next_retry_at", "id")
        .first()
    )
    if job:
        job.status = Notification.Status.PROCESSING
        job.claimed_at = now
        job.attempt_count += 1
        job.save(update_fields=["status", "claimed_at", "attempt_count", "updated_at"])
        return job.pk, now
    return None


def send_notification(job):
    event = job.enrollment.event
    reminder = job.kind == Notification.Kind.REMINDER
    heading = "Your event starts soon" if reminder else "Thanks for enrolling"
    message = (
        "Here are your upcoming event details."
        if reminder
        else "Your seat is confirmed. We look forward to seeing you."
    )
    if not reminder and event.ends_at <= timezone.now():
        message = "Thanks for taking part in the event. Here are the session details."
    start = event.starts_at.strftime("%Y-%m-%d %H:%M")
    body = f"{message}\n\n{event.title}\n{start} UTC\n{event.location}\n{event.language}"
    email = EmailMultiAlternatives(
        f"{heading} - {event.title}".replace("\r", " ").replace("\n", " "),
        body,
        settings.DEFAULT_FROM_EMAIL,
        [job.enrollment.seeker.account.normalized_email],
    )
    email.attach_alternative(
        render_to_string(
            "events/notification.html",
            {
                "heading": heading,
                "message": message,
                "event": event,
                "start": start,
            },
        ),
        "text/html",
    )
    if email.send() != 1:
        raise OSError("No message accepted by backend")


@transaction.atomic
def process_job(pk, lease):
    current = Notification.objects.filter(
        pk=pk, status=Notification.Status.PROCESSING, claimed_at=lease
    )
    job = (
        current.select_for_update(of=("self",))
        .select_related("enrollment__seeker__account", "enrollment__event")
        .first()
    )
    if job is None:
        return
    enrollment = job.enrollment
    now = timezone.now()
    invalid = (
        enrollment.status != Enrollment.Status.ENROLLED
        or not verified_profile(enrollment.seeker)
        or (job.kind == Notification.Kind.REMINDER and enrollment.event.starts_at <= now)
    )
    if invalid:
        current.update(status=Notification.Status.CANCELED, updated_at=now)
        return
    try:
        send_notification(job)
    except Exception as exc:
        status = (
            Notification.Status.FAILED
            if job.attempt_count >= MAX_ATTEMPTS
            else Notification.Status.PENDING
        )
        current.update(
            status=status,
            last_error=type(exc).__name__,
            next_retry_at=now + timedelta(minutes=2 ** (job.attempt_count - 1)),
            updated_at=now,
        )
    else:
        current.update(
            status=Notification.Status.SENT,
            sent_at=timezone.now(),
            last_error="",
            updated_at=timezone.now(),
        )


@shared_task(soft_time_limit=240, time_limit=300)
def process_due_emails():
    now = timezone.now()
    stale = Notification.objects.filter(
        status=Notification.Status.PROCESSING, claimed_at__lte=now - LEASE
    )
    stale.filter(attempt_count__gte=MAX_ATTEMPTS).update(
        status=Notification.Status.FAILED,
        last_error="LeaseExpired",
        updated_at=now,
    )
    stale.filter(attempt_count__lt=MAX_ATTEMPTS).update(
        status=Notification.Status.PENDING,
        next_retry_at=now,
        updated_at=now,
    )
    for _ in range(50):
        claimed = claim_job(timezone.now())
        if claimed is None:
            break
        process_job(*claimed)
