from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from events.enrollment_services import enroll
from events.models import Enrollment, Event, Notification, UserProfile

pytestmark = pytest.mark.django_db


def test_seed_requires_development_settings(settings):
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("seed_demo")
    with pytest.raises(CommandError):
        call_command("demo_due_emails", 1)


def test_seed_is_idempotent_and_contains_expected_fixtures(settings):
    settings.DEBUG = True
    call_command("seed_demo")
    call_command("seed_demo")
    assert UserProfile.objects.filter(role=UserProfile.Role.SEEKER).count() == 5
    assert UserProfile.objects.filter(role=UserProfile.Role.FACILITATOR).count() == 2
    assert Event.objects.count() == 5
    assert Event.objects.filter(ends_at__lt=timezone.now()).exists()
    assert Event.objects.filter(capacity__isnull=True).exists()
    assert Enrollment.objects.filter(status=Enrollment.Status.CANCELED).exists()


def test_email_demo_advances_only_pending_notification(settings, event, profile):
    settings.DEBUG = True
    booking = enroll(event.pk, profile().user)
    with pytest.raises(CommandError):
        call_command("demo_due_emails", booking.pk + 1)
    with patch("events.management.commands.demo_due_emails.process_due_emails.delay") as delay:
        call_command("demo_due_emails", booking.pk)
    delay.assert_called_once_with()
    assert Notification.objects.filter(next_retry_at__lte=timezone.now()).count() == 2
