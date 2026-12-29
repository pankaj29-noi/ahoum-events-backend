from django.db import IntegrityError, transaction
from django.utils import timezone

from .errors import Conflict, Missing
from .models import Enrollment, Event
from .notification_services import cancel_notifications, schedule_notifications


def active_enrollments(event: Event):
    return event.enrollments.filter(status=Enrollment.Status.ENROLLED)


def enroll(event_id: int, seeker) -> Enrollment:
    try:
        with transaction.atomic():
            event = Event.objects.select_for_update().filter(pk=event_id).first()
            if event is None:
                raise Missing("Event not found.", code="event_not_found")
            if event.starts_at <= timezone.now():
                raise Conflict(
                    "Enrollment closes when the event starts.", code="event_already_started"
                )
            active = active_enrollments(event)
            if active.filter(seeker=seeker).exists():
                raise Conflict("You are already enrolled.", code="already_enrolled")
            if event.capacity is not None and active.count() >= event.capacity:
                raise Conflict("Event capacity has been reached.", code="event_full")
            enrollment = Enrollment.objects.create(event=event, seeker=seeker)
            schedule_notifications(enrollment)
            return enrollment
    except IntegrityError as exc:
        if (
            getattr(getattr(exc.__cause__, "diag", None), "constraint_name", None)
            == "one_active_enrollment"
        ):
            raise Conflict("You are already enrolled.", code="already_enrolled") from exc
        raise


@transaction.atomic
def cancel(enrollment_id: int, seeker, check_permission) -> Enrollment:
    owned = Enrollment.objects.filter(pk=enrollment_id, seeker=seeker)
    event_id = owned.values_list("event_id", flat=True).first()
    event = Event.objects.select_for_update().filter(pk=event_id).first()
    if not event:
        raise Missing("Enrollment not found.", code="enrollment_not_found")
    enrollment = owned.select_for_update().get()
    check_permission(enrollment)
    if enrollment.status == Enrollment.Status.CANCELED:
        raise Conflict("Enrollment is already canceled.", code="already_canceled")
    now = timezone.now()
    if event.starts_at <= now:
        raise Conflict("Cancellation closes when the event starts.", code="event_already_started")
    enrollment.status = Enrollment.Status.CANCELED
    enrollment.canceled_at = now
    enrollment.save(update_fields=["status", "canceled_at", "updated_at"])
    cancel_notifications(enrollment)
    enrollment.event = event
    return enrollment
