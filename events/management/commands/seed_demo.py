from datetime import timedelta
from uuid import NAMESPACE_URL, uuid5

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from events.models import Enrollment, Event, UserProfile

DEMO_PASSWORD = "Ahoum-Demo-Local-482!"


class Command(BaseCommand):
    help = "Create or reuse a small local dataset using relative event dates."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is available only in development settings.")
        facilitators = [self.account(UserProfile.Role.FACILITATOR, n) for n in range(1, 3)]
        seekers = [self.account(UserProfile.Role.SEEKER, n) for n in range(1, 6)]
        now = timezone.now()
        definitions = [
            ("Guided Meditation", "A 60-minute guided practice for small groups.", 24, 25, 2),
            ("Yoga for Beginners", "Accessible movement and pose instruction.", 48, 49, None),
            (
                "Mindfulness Workshop",
                "Practical exercises for managing daily stress.",
                -24,
                -23,
                10,
            ),
            ("Breathwork Session", "An instructor-led breathing workshop.", -1, 1, 8),
            ("Sound Healing", "A group session focused on listening and relaxation.", 72, 73, 15),
        ]
        for index, (title, description, start, end, capacity) in enumerate(definitions):
            event, created = Event.objects.get_or_create(
                title=title,
                created_by=facilitators[index % 2],
                defaults={
                    "description": description,
                    "language": "English",
                    "location": "New Delhi",
                    "starts_at": now + timedelta(hours=start),
                    "ends_at": now + timedelta(hours=end),
                    "capacity": capacity,
                },
            )
            if not created:
                continue
            for seeker in seekers[:2] if index == 0 else [seekers[index]]:
                Enrollment.objects.create(event=event, seeker=seeker)
            if index == 1:
                Enrollment.objects.create(
                    event=event,
                    seeker=seekers[4],
                    status=Enrollment.Status.CANCELED,
                    canceled_at=now,
                )
        self.stdout.write(self.style.SUCCESS("Demo accounts and events are ready."))

    def account(self, role, number):
        email = f"{role.lower()}{number}@demo.example"
        profile = UserProfile.objects.filter(normalized_email=email).first()
        if profile:
            return profile.user
        user = get_user_model().objects.create_user(
            username=uuid5(NAMESPACE_URL, email).hex,
            email=email,
            password=DEMO_PASSWORD,
        )
        UserProfile.objects.create(
            user=user, normalized_email=email, role=role, is_email_verified=True
        )
        return user
