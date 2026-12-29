from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from events.models import Notification
from events.tasks import process_due_emails


class Command(BaseCommand):
    help = "Advance a local enrollment's pending notifications and queue the worker."

    def add_arguments(self, parser):
        parser.add_argument("enrollment_id", type=int)

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("This command requires development settings.")
        count = Notification.objects.filter(
            enrollment_id=options["enrollment_id"],
            status=Notification.Status.PENDING,
        ).update(next_retry_at=timezone.now())
        if not count:
            raise CommandError("No pending notifications exist for that enrollment.")
        process_due_emails.delay()
        self.stdout.write(self.style.SUCCESS(f"Queued {count} due notifications."))
