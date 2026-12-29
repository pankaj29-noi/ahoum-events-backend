from django.db.models import Case, IntegerField, Q, Value, When
from django.db.models.functions import Lower
from django.utils import timezone
from django_filters import rest_framework as filters
from rest_framework.exceptions import ValidationError

from .models import Event


class EventFilter(filters.FilterSet):
    location = filters.CharFilter(method="exact_lower")
    language = filters.CharFilter(method="exact_lower")
    q = filters.CharFilter(method="text_search")
    starts_after = filters.IsoDateTimeFilter(field_name="starts_at", lookup_expr="gte")
    starts_before = filters.IsoDateTimeFilter(field_name="starts_at", lookup_expr="lte")
    ordering = filters.ChoiceFilter(
        choices=[
            (value, value)
            for value in ("starts_at", "-starts_at", "ends_at", "-ends_at", "title", "-title")
        ],
        method="sort_events",
    )

    class Meta:
        model = Event
        fields = []

    def filter_queryset(self, queryset):
        lower = self.form.cleaned_data.get("starts_after")
        upper = self.form.cleaned_data.get("starts_before")
        if lower and upper and lower > upper:
            raise ValidationError(
                "starts_after must precede starts_before.", code="invalid_date_range"
            )
        return super().filter_queryset(queryset)

    def exact_lower(self, queryset, name, value):
        return queryset.alias(filter_value=Lower(name)).filter(filter_value=Lower(Value(value)))

    def text_search(self, queryset, name, value):
        return queryset.filter(Q(title__icontains=value) | Q(description__icontains=value))

    def sort_events(self, queryset, name, value):
        return queryset.order_by(value, "id")


def browse_events():
    now = timezone.now()
    return Event.objects.alias(
        phase=Case(
            When(starts_at__gt=now, then=Value(0)),
            When(ends_at__gt=now, then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        ),
    ).order_by("phase", "starts_at", "id")
