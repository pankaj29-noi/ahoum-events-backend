from datetime import timedelta
from uuid import uuid4

import factory
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from events.models import Event, UserProfile


class ProfileFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = UserProfile

    normalized_email = factory.Sequence(lambda n: f"user{n}@example.net")
    role = UserProfile.Role.SEEKER
    is_email_verified = True

    @factory.lazy_attribute
    def user(self):
        return get_user_model().objects.create_user(
            username=uuid4().hex,
            email=self.normalized_email,
            password="Sample-testing-847!",
        )


@pytest.fixture
def profile():
    return ProfileFactory


@pytest.fixture
def event(profile):
    start = timezone.now() + timedelta(days=1)
    return Event.objects.create(
        title="Guided meditation",
        description="Mindfulness and stress management",
        language="English",
        location="Delhi",
        starts_at=start,
        ends_at=start + timedelta(hours=1),
        capacity=5,
        created_by=profile(role=UserProfile.Role.FACILITATOR).user,
    )


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture(autouse=True)
def clear_throttles():
    cache.clear()
