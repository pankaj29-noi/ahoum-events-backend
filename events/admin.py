from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin

from .models import Enrollment, Event, Notification, UserProfile


class InspectOnlyAdmin(admin.ModelAdmin):
    """Use application services for mutations that affect business invariants."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UserProfile)
class UserProfileAdmin(InspectOnlyAdmin):
    list_display = ("normalized_email", "role", "is_email_verified", "created_at")
    list_filter = ("role", "is_email_verified")
    search_fields = ("normalized_email",)


@admin.register(Event)
class EventAdmin(InspectOnlyAdmin):
    list_display = ("title", "starts_at", "language", "location", "capacity")
    list_filter = ("language", "location", "starts_at")
    search_fields = ("title", "created_by__email")


@admin.register(Enrollment)
class EnrollmentAdmin(InspectOnlyAdmin):
    list_display = ("event", "seeker", "status", "enrolled_at", "canceled_at")
    list_filter = ("status",)
    search_fields = ("event__title", "seeker__email")
    list_select_related = ("event", "seeker")


@admin.register(Notification)
class NotificationAdmin(InspectOnlyAdmin):
    list_display = ("enrollment_id", "kind", "scheduled_at", "status", "attempt_count")
    list_filter = ("kind", "status")
    search_fields = ("enrollment__event__title", "enrollment__seeker__email")


class AhoumUserAdmin(UserAdmin):
    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if obj and hasattr(obj, "account"):
            return (*fields, "email")
        return fields


admin.site.unregister(get_user_model())
admin.site.register(get_user_model(), AhoumUserAdmin)
