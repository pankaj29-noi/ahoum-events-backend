from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from . import enrollment_services
from .errors import Conflict, Missing
from .filters import EventFilter, browse_events
from .models import Enrollment, Event
from .notification_services import reschedule_reminders
from .permissions import IsEnrollmentOwner, IsEventOwner, IsFacilitator, IsSeeker, IsVerifiedUser
from .serializers import EnrollmentSerializer, EventSerializer, OwnedEventSerializer


class EventCollectionView(generics.ListCreateAPIView):
    serializer_class = EventSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = EventFilter
    queryset = Event.objects.all()

    def get_permissions(self):
        return [IsFacilitator()] if self.request.method == "POST" else [IsVerifiedUser()]

    def get_queryset(self):
        return browse_events()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class OwnedEventsView(generics.ListAPIView):
    permission_classes = [IsFacilitator]
    serializer_class = OwnedEventSerializer
    queryset = Event.objects.none()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        return (
            Event.objects.filter(created_by=self.request.user)
            .annotate(
                total_enrollments=Count(
                    "enrollments", filter=Q(enrollments__status=Enrollment.Status.ENROLLED)
                ),
            )
            .order_by("starts_at", "id")
        )


class EventDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = EventSerializer
    queryset = Event.objects.all()

    def get_permissions(self):
        return (
            [IsVerifiedUser()]
            if self.request.method in {"GET", "HEAD", "OPTIONS"}
            else [IsEventOwner()]
        )

    def get_object(self):
        events = self.get_queryset()
        if self.request.method in {"PATCH", "PUT", "DELETE"}:
            events = events.select_for_update()
        event = events.filter(pk=self.kwargs["pk"]).first()
        if not event:
            raise Missing("Event not found.", code="event_not_found")
        self.check_object_permissions(self.request, event)
        return event

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)

    def perform_update(self, serializer):
        event = serializer.instance
        if event.starts_at <= timezone.now():
            raise Conflict("Started events cannot be edited.", code="event_already_started")
        capacity = serializer.validated_data.get("capacity")
        if (
            capacity is not None
            and capacity < enrollment_services.active_enrollments(event).count()
        ):
            raise ValidationError(
                "Capacity cannot be below active enrollments.", code="invalid_capacity"
            )
        old_start = event.starts_at
        serializer.save()
        if event.starts_at != old_start:
            reschedule_reminders(event)

    def perform_destroy(self, instance):
        if instance.starts_at <= timezone.now():
            raise Conflict("Started events cannot be deleted.", code="event_already_started")
        instance.delete()


class EnrollView(generics.GenericAPIView):
    permission_classes = [IsSeeker]
    serializer_class = EnrollmentSerializer
    queryset = Event.objects.none()

    @extend_schema(
        request=None,
        responses={201: EnrollmentSerializer},
        description="Seeker only. A duplicate or full event returns 409.",
    )
    def post(self, request, pk):
        enrollment = enrollment_services.enroll(pk, request.user)
        return Response(self.get_serializer(enrollment).data, status=201)


class CancelView(generics.GenericAPIView):
    permission_classes = [IsEnrollmentOwner]
    serializer_class = EnrollmentSerializer
    queryset = Enrollment.objects.none()

    @extend_schema(request=None, responses=EnrollmentSerializer)
    def post(self, request, pk):
        enrollment = enrollment_services.cancel(
            pk, request.user, lambda obj: self.check_object_permissions(request, obj)
        )
        return Response(self.get_serializer(enrollment).data)


class EnrollmentListView(generics.ListAPIView):
    permission_classes = [IsSeeker]
    serializer_class = EnrollmentSerializer
    queryset = Enrollment.objects.none()
    period = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        enrollments = Enrollment.objects.filter(seeker=self.request.user).select_related("event")
        if not self.period:
            return enrollments.order_by("-enrolled_at", "-id")
        active = enrollments.filter(status=Enrollment.Status.ENROLLED)
        now = timezone.now()
        if self.period == "past":
            return active.filter(event__ends_at__lte=now).order_by("-event__ends_at", "id")
        if self.period == "ongoing":
            return active.filter(event__starts_at__lte=now, event__ends_at__gt=now).order_by(
                "event__starts_at", "id"
            )
        return active.filter(event__starts_at__gt=now).order_by("event__starts_at", "id")
