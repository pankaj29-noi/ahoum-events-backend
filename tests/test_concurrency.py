from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection, connections
from rest_framework.test import APIClient

from events.models import Enrollment, UserProfile

pytestmark = pytest.mark.django_db(transaction=True)


def compete(actions):
    assert connection.vendor == "postgresql"
    barrier = Barrier(len(actions), timeout=20)

    def run(action):
        try:
            client = APIClient()
            user, method, path, data = action
            if user:
                client.force_authenticate(user)
            barrier.wait()
            response = getattr(client, method)(path, data, format="json")
            return response.status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(actions)) as executor:
        return sorted(executor.map(run, actions))


def post(user, path):
    return user, "post", path, {}


def test_twenty_seekers_five_seats(event, profile):
    path = f"/events/{event.pk}/enroll"
    assert compete([post(profile().user, path) for _ in range(20)]) == [201] * 5 + [409] * 15
    assert Enrollment.objects.filter(event=event, status="enrolled").count() == 5


def test_one_seeker_concurrent_requests(event, profile):
    action = post(profile().user, f"/events/{event.pk}/enroll")
    assert compete([action] * 6) == [201] + [409] * 5
    assert Enrollment.objects.count() == 1


def test_cancellation_races_enrollment(event, profile):
    event.capacity = 1
    event.save()
    first = profile().user
    enrollment = Enrollment.objects.create(event=event, seeker=first)
    results = compete(
        [
            post(first, f"/enrollments/{enrollment.pk}/cancel"),
            post(profile().user, f"/events/{event.pk}/enroll"),
        ]
    )
    enrollment.refresh_from_db()
    assert enrollment.status == "canceled"
    assert results in ([200, 201], [200, 409])
    assert Enrollment.objects.filter(event=event, status="enrolled").count() == int(201 in results)


def test_capacity_update_races_enrollment(event, profile):
    Enrollment.objects.create(event=event, seeker=profile().user)
    results = compete(
        [
            (event.created_by, "patch", f"/events/{event.pk}", {"capacity": 1}),
            post(profile().user, f"/events/{event.pk}/enroll"),
        ]
    )
    assert results in ([200, 409], [201, 400])
    event.refresh_from_db()
    assert Enrollment.objects.filter(event=event, status="enrolled").count() <= event.capacity


def test_concurrent_duplicate_signup():
    data = {"email": "Race@example.net", "password": "Race-Pass-945!", "role": "Seeker"}
    requests = [(None, "post", "/auth/signup", data)] * 4
    assert compete(requests) == [201, 409, 409, 409]
    assert UserProfile.objects.filter(normalized_email="race@example.net").count() == 1
