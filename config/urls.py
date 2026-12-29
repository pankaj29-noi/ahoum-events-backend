from django.contrib import admin
from django.http import JsonResponse
from django.urls import path, re_path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from events.auth_views import (
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    ResendView,
    SignupView,
    VerifyView,
)
from events.views import (
    CancelView,
    EnrollmentListView,
    EnrollView,
    EventCollectionView,
    EventDetailView,
    OwnedEventsView,
)

from .health import health, readiness


def api_not_found(request):
    return JsonResponse({"detail": "Resource not found.", "code": "not_found"}, status=404)


urlpatterns = [
    path("auth/signup", SignupView.as_view()),
    path("auth/verify-email", VerifyView.as_view()),
    path("auth/resend-otp", ResendView.as_view()),
    path("auth/login", LoginView.as_view()),
    path("auth/refresh", RefreshView.as_view()),
    path("auth/logout", LogoutView.as_view()),
    path("auth/me", MeView.as_view()),
    path("events", EventCollectionView.as_view()),
    path("events/my-events", OwnedEventsView.as_view()),
    path("events/<int:pk>", EventDetailView.as_view()),
    path("events/<int:pk>/enroll", EnrollView.as_view()),
    path("enrollments", EnrollmentListView.as_view()),
    path("enrollments/past", EnrollmentListView.as_view(period="past")),
    path("enrollments/upcoming", EnrollmentListView.as_view(period="upcoming")),
    path("enrollments/ongoing", EnrollmentListView.as_view(period="ongoing")),
    path("enrollments/<int:pk>/cancel", CancelView.as_view()),
    path("health", health),
    path("health/ready", readiness),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema")),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema")),
    path("admin/", admin.site.urls),
    re_path(r"^.*$", api_not_found),
]
