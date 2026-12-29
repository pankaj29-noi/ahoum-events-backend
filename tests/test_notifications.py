from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core import mail
from django.utils import timezone
from freezegun import freeze_time

from events.enrollment_services import enroll
from events.models import Event, Notification
from events.tasks import LEASE, claim_job, process_due_emails

pytestmark = pytest.mark.django_db


def test_due_times_and_no_duplicate_delivery(event, profile):
    with freeze_time() as clock:
        booking = enroll(event.pk, profile().user)
        follow_up = booking.notification_set.get(kind="follow_up")
        reminder = booking.notification_set.get(kind="reminder")
        assert follow_up.scheduled_at == booking.enrolled_at + timedelta(hours=1)
        assert reminder.scheduled_at == event.starts_at - timedelta(hours=1)
        process_due_emails()
        assert not mail.outbox
        clock.tick(timedelta(hours=1))
        process_due_emails()
        process_due_emails()
        assert len(mail.outbox) == 1
        assert "Guided meditation" in mail.outbox[0].body
        assert mail.outbox[0].alternatives[0].mimetype == "text/html"
        clock.move_to(reminder.scheduled_at)
        process_due_emails()
        assert len(mail.outbox) == 2


def test_claim_failure_retry_and_stale_recovery(event, profile):
    booking = enroll(event.pk, profile().user)
    follow_up = booking.notification_set.get(kind="follow_up")
    with freeze_time(follow_up.scheduled_at) as clock:
        assert claim_job(timezone.now())[0] == follow_up.pk
        assert claim_job(timezone.now()) is None
        clock.tick(LEASE)
        with patch("events.tasks.send_notification", side_effect=OSError("mail server failed")):
            process_due_emails()
        follow_up.refresh_from_db()
        assert (follow_up.status, follow_up.attempt_count, follow_up.last_error) == (
            "pending",
            2,
            "OSError",
        )
        clock.move_to(follow_up.next_retry_at)
        process_due_emails()
        follow_up.refresh_from_db()
        assert follow_up.status == "sent"


def test_rescheduling_and_canceled_jobs(api, event, profile):
    seeker = profile().user
    booking = enroll(event.pk, seeker)
    api.force_authenticate(event.created_by)
    new_start = event.starts_at + timedelta(minutes=20)
    response = api.patch(f"/events/{event.pk}", {"starts_at": new_start.isoformat()})
    assert response.status_code == 200, response.data
    reminder = booking.notification_set.get(kind="reminder")
    assert reminder.scheduled_at == new_start - timedelta(hours=1)
    api.force_authenticate(seeker)
    assert api.post(f"/enrollments/{booking.pk}/cancel").status_code == 200
    with freeze_time(reminder.scheduled_at):
        process_due_emails()
        assert not mail.outbox


def test_late_enrollment_and_expired_reminder(event, profile):
    with freeze_time(event.starts_at - timedelta(minutes=20)):
        booking = enroll(event.pk, profile().user)
        reminder = booking.notification_set.get(kind="reminder")
        assert reminder.scheduled_at == booking.enrolled_at
    with freeze_time(event.starts_at):
        process_due_emails()
        reminder.refresh_from_db()
        assert reminder.status == "canceled"
        assert not mail.outbox


def test_retry_limit_and_deleted_events(event, profile):
    booking = enroll(event.pk, profile().user)
    follow_up = booking.notification_set.get(kind="follow_up")
    Notification.objects.filter(pk=follow_up.pk).update(attempt_count=4)
    with (
        freeze_time(follow_up.scheduled_at),
        patch("events.tasks.send_notification", side_effect=OSError),
    ):
        process_due_emails()
    follow_up.refresh_from_db()
    assert follow_up.status == "failed"
    Event.objects.filter(pk=event.pk).delete()
    assert not Notification.objects.exists()


def test_follow_up_still_sent_when_event_ends_within_first_hour(event, profile):
    with freeze_time() as clock:
        now = timezone.now()
        event.starts_at = now + timedelta(minutes=5)
        event.ends_at = now + timedelta(minutes=25)
        event.save()
        booking = enroll(event.pk, profile().user)
        clock.move_to(booking.enrolled_at + timedelta(hours=1))
        process_due_emails()
    assert booking.notification_set.get(kind="follow_up").status == "sent"
    assert booking.notification_set.get(kind="reminder").status == "canceled"
    assert "Thanks for taking part" in mail.outbox[0].body


def test_reschedule_releases_unused_final_claim_without_extra_attempt(api, event, profile):
    from events.tasks import MAX_ATTEMPTS, process_job

    booking = enroll(event.pk, profile().user)
    reminder = booking.notification_set.get(kind="reminder")
    now = timezone.now()
    Notification.objects.filter(pk=reminder.pk).update(
        attempt_count=MAX_ATTEMPTS - 1,
        next_retry_at=now,
    )
    claim = claim_job(now)
    assert claim[0] == reminder.pk
    api.force_authenticate(event.created_by)
    start = event.starts_at + timedelta(minutes=5)
    response = api.patch(f"/events/{event.pk}", {"starts_at": start.isoformat()})
    assert response.status_code == 200
    process_job(*claim)
    reminder.refresh_from_db()
    assert reminder.status == "pending" and reminder.attempt_count == MAX_ATTEMPTS - 1
    assert not mail.outbox
    with (
        freeze_time(reminder.scheduled_at),
        patch("events.tasks.send_notification", side_effect=OSError),
    ):
        process_due_emails()
    reminder.refresh_from_db()
    assert reminder.attempt_count == MAX_ATTEMPTS and reminder.status == "failed"


def test_delivery_uses_verified_email_if_user_record_differs(event, profile):
    user = profile()
    user.user.email = "different@example.net"
    user.user.save(update_fields=["email"])
    booking = enroll(event.pk, user.user)
    with freeze_time(booking.enrolled_at + timedelta(hours=1)):
        process_due_emails()
    assert mail.outbox[0].to == [user.normalized_email]
