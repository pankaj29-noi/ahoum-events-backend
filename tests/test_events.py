from datetime import timedelta

import pytest
from django.utils import timezone

from events.models import Enrollment, Event, Notification, UserProfile

pytestmark = pytest.mark.django_db


def test_facilitator_crud_and_permissions(api, profile, event):
    payload = {
        "title": "Breathwork",
        "description": "Small group session",
        "language": "Hindi",
        "location": "Delhi",
        "starts_at": event.starts_at,
        "ends_at": event.ends_at,
        "capacity": None,
    }
    assert api.get("/events").status_code == 401
    api.force_authenticate(profile().user)
    assert api.post("/events", payload, format="json").status_code == 403
    assert api.get(f"/events/{event.id}").status_code == 200
    api.force_authenticate(profile(role=UserProfile.Role.FACILITATOR).user)
    assert api.patch(f"/events/{event.id}", {"capacity": 2}).status_code == 403
    assert api.delete(f"/events/{event.id}").status_code == 403
    assert api.post(f"/events/{event.id}/enroll").status_code == 403
    created = api.post("/events", payload, format="json")
    assert created.status_code == 201, created.data
    pk = created.data["id"]
    assert api.patch(f"/events/{pk}", {"created_by": event.created_by_id}).status_code == 400
    assert (
        api.put(f"/events/{pk}", {**payload, "title": "Updated"}, format="json").data["title"]
        == "Updated"
    )
    assert api.get("/events/my-events").data["results"][0]["available_seats"] is None
    assert api.delete(f"/events/{pk}").status_code == 204


@pytest.mark.parametrize("capacity", [0, -1])
def test_event_validation(api, event, capacity):
    api.force_authenticate(event.created_by)
    url = f"/events/{event.id}"
    assert api.patch(url, {"capacity": capacity}).status_code == 400
    assert api.patch(url, {"ends_at": event.starts_at.isoformat()}).status_code == 400
    assert api.patch(url, {"starts_at": timezone.now().isoformat()}).status_code == 400


def test_combined_filters_and_pagination(api, profile, event):
    api.force_authenticate(profile().user)
    query = {
        "q": "management",
        "language": "ENGLISH",
        "location": "delhi",
        "starts_after": (event.starts_at - timedelta(minutes=1)).isoformat(),
        "starts_before": event.starts_at.isoformat(),
        "ordering": "-starts_at",
        "page_size": 1,
    }
    data = api.get("/events", query).data
    assert set(data) == {"count", "next", "previous", "results"}
    assert [item["id"] for item in data["results"]] == [event.id]
    assert api.get("/events", {"q": "Guided"}).data["count"] == 1
    assert api.get("/events", {"starts_after": "nonsense"}).status_code == 400
    assert (
        api.get(
            "/events",
            {
                "starts_after": event.ends_at.isoformat(),
                "starts_before": event.starts_at.isoformat(),
            },
        ).data["code"]
        == "invalid_date_range"
    )
    assert api.get("/events", {"ordering": "created_by"}).status_code == 400


def test_enrollment_lifecycle(api, profile, event):
    event.capacity = 1
    event.save()
    first, second = profile().user, profile().user
    url = f"/events/{event.pk}/enroll"
    api.force_authenticate(first)
    enrolled = api.post(url)
    assert enrolled.status_code == 201
    assert api.post(url).data["code"] == "already_enrolled"
    cancel = f"/enrollments/{enrolled.data['id']}/cancel"
    api.force_authenticate(second)
    assert api.post(url).data["code"] == "event_full"
    assert api.post(cancel).status_code == 404
    assert api.get("/enrollments").data["count"] == 0
    api.force_authenticate(first)
    assert api.post(cancel).data["status"] == "canceled"
    assert api.post(cancel).data["code"] == "already_canceled"
    assert api.get("/enrollments/upcoming").data["count"] == 0
    assert Notification.objects.filter(status="canceled").count() == 2
    renewed = api.post(url)
    assert renewed.data["id"] != enrolled.data["id"]
    assert api.get("/enrollments").data["count"] == 2
    assert api.get("/enrollments/upcoming").data["count"] == 1
    now = timezone.now()
    Event.objects.filter(pk=event.pk).update(
        starts_at=now - timedelta(minutes=5), ends_at=now + timedelta(minutes=5)
    )
    assert api.get("/enrollments/ongoing").data["count"] == 1
    assert api.get("/enrollments/upcoming").data["count"] == 0
    assert api.post(url).data["code"] == "event_already_started"
    Event.objects.filter(pk=event.pk).update(ends_at=now - timedelta(minutes=1))
    assert api.get("/enrollments/past").data["count"] == 1
    assert Enrollment.objects.filter(status="enrolled").count() == 1


def test_counts_and_bounded_query_count(api, event, profile, django_assert_max_num_queries):
    Enrollment.objects.create(event=event, seeker=profile().user)
    Enrollment.objects.create(event=event, seeker=profile().user)
    api.force_authenticate(event.created_by)
    with django_assert_max_num_queries(3):
        data = api.get("/events/my-events").data["results"][0]
    assert (data["total_enrollments"], data["available_seats"]) == (2, 3)
    assert api.patch(f"/events/{event.pk}", {"capacity": 1}).data["code"] == "invalid_capacity"


def test_service_health_and_schema(api, settings):
    settings.DEBUG = False
    assert api.get("/health").data == {"status": "ok"}
    assert api.get("/health/ready").status_code == 200
    assert api.get("/api/schema/").status_code == 200
    assert api.get("/api/docs/").status_code == 200
    assert api.get("/api/redoc/").status_code == 200
    assert api.get("/missing").json()["code"] == "not_found"


def test_unlimited_capacity_and_missing_objects(api, event, profile):
    event.capacity = None
    event.save()
    for _ in range(6):
        api.force_authenticate(profile().user)
        assert api.post(f"/events/{event.pk}/enroll").status_code == 201
    assert api.get(f"/events/{event.pk + 1}").data["code"] == "event_not_found"
    assert api.post(f"/events/{event.pk + 1}/enroll").data["code"] == "event_not_found"
    assert Enrollment.objects.filter(event=event).count() == 6


def test_started_events_cannot_be_edited_deleted_or_canceled(api, event, profile):
    seeker = profile().user
    api.force_authenticate(seeker)
    booking = api.post(f"/events/{event.pk}/enroll").data
    Event.objects.filter(pk=event.pk).update(starts_at=timezone.now())
    assert api.post(f"/enrollments/{booking['id']}/cancel").data["code"] == "event_already_started"
    api.force_authenticate(event.created_by)
    assert api.patch(f"/events/{event.pk}", {"title": "Late edit"}).status_code == 409
    assert api.delete(f"/events/{event.pk}").status_code == 409


def test_readiness_reports_dependency_failure(api):
    from unittest.mock import patch

    with patch("config.health.cache.get", side_effect=ConnectionError):
        assert api.get("/health/ready").status_code == 503


def test_api_404_envelope_in_development(api, settings):
    settings.DEBUG = True
    response = api.get("/events/missing")
    assert response.status_code == 404
    assert response.json() == {"detail": "Resource not found.", "code": "not_found"}


def test_oversized_json_is_rejected_before_mutation(api, event, settings):
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 100
    api.force_authenticate(event.created_by)
    response = api.patch(f"/events/{event.pk}", {"description": "x" * 200}, format="json")
    assert response.status_code == 413
    assert response.data["code"] == "payload_too_large"
    event.refresh_from_db()
    assert event.description != "x" * 200
