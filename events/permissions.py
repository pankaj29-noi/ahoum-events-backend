from rest_framework.permissions import BasePermission

from .models import UserProfile


def verified_profile(user):
    profile = getattr(user, "account", None)
    if user.is_active and profile and profile.is_email_verified:
        return profile
    return None


class IsVerifiedUser(BasePermission):
    def has_permission(self, request, view):
        return bool(verified_profile(request.user))


class IsSeeker(IsVerifiedUser):
    def has_permission(self, request, view):
        profile = verified_profile(request.user)
        return bool(profile and profile.role == UserProfile.Role.SEEKER)


class IsFacilitator(IsVerifiedUser):
    def has_permission(self, request, view):
        profile = verified_profile(request.user)
        return bool(profile and profile.role == UserProfile.Role.FACILITATOR)


class IsEventOwner(IsFacilitator):
    def has_object_permission(self, request, view, obj):
        return obj.created_by_id == request.user.pk


class IsEnrollmentOwner(IsSeeker):
    def has_object_permission(self, request, view, obj):
        return obj.seeker_id == request.user.pk
