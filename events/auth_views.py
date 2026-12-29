from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.db import transaction
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from . import account_services
from .models import UserProfile
from .permissions import verified_profile
from .serializers import EmailSerializer, LoginSerializer, SignupSerializer, VerifySerializer

User = get_user_model()
SIGNUP_COOKIE = "ahoum_signup"
SIGNUP_COOKIE_AGE = 24 * 60 * 60


def signup_binding(request):
    return request.get_signed_cookie(SIGNUP_COOKIE, default="", max_age=SIGNUP_COOKIE_AGE)


class DetailSerializer(serializers.Serializer):
    detail = serializers.CharField()


class PublicUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="user_id")
    email = serializers.EmailField(source="normalized_email")
    role = serializers.CharField()


class RefreshInput(serializers.Serializer):
    refresh = serializers.CharField()


class PublicAuthView(GenericAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def validated_data(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data


class SignupView(PublicAuthView):
    serializer_class = SignupSerializer

    @extend_schema(
        responses={201: DetailSerializer},
        description="Create an inactive account and dispatch an OTP after commit.",
    )
    def post(self, request):
        account = account_services.register(**self.validated_data(request))
        response = Response(
            {"detail": "Registration accepted. Check your email for a verification code."},
            status=201,
        )
        response.set_signed_cookie(
            SIGNUP_COOKIE,
            account_services.registration_binding(account),
            max_age=SIGNUP_COOKIE_AGE,
            path="/auth",
            httponly=True,
            secure=request.is_secure(),
            samesite="Strict",
        )
        return response


class VerifyView(PublicAuthView):
    serializer_class = VerifySerializer

    @extend_schema(
        responses=DetailSerializer,
        description="Send the OTP using the same client cookie jar used for signup.",
    )
    def post(self, request):
        account_services.verify(**self.validated_data(request), binding=signup_binding(request))
        response = Response({"detail": "Email verified."})
        response.delete_cookie(SIGNUP_COOKIE, path="/auth", samesite="Strict")
        return response


class ResendView(PublicAuthView):
    serializer_class = EmailSerializer
    throttle_scope = "resend"

    @extend_schema(
        responses={202: DetailSerializer},
        description="A generic response covers unknown addresses, cooldowns and successful requests.",
    )
    def post(self, request):
        account_services.resend(**self.validated_data(request), binding=signup_binding(request))
        return Response({"detail": "If eligible, a verification code will be sent."}, status=202)


class LoginView(PublicAuthView):
    serializer_class = LoginSerializer
    throttle_scope = "login"

    @extend_schema(
        responses=inline_serializer(
            "LoginResult",
            fields={
                "access": serializers.CharField(),
                "refresh": serializers.CharField(),
                "user": PublicUserSerializer(),
            },
        )
    )
    def post(self, request):
        data = self.validated_data(request)
        profile = UserProfile.objects.for_email(data["email"]).select_related("user").first()
        user = profile.user if profile else None
        if user is None:
            make_password(data["password"])
        if not user or not user.check_password(data["password"]) or not verified_profile(user):
            raise AuthenticationFailed("Invalid email or password.", code="invalid_credentials")
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": PublicUserSerializer(user.account).data,
            }
        )

    def get_authenticate_header(self, request):
        return 'Bearer realm="api"'


class EligibleRefreshSerializer(TokenRefreshSerializer):
    @transaction.atomic
    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        user = (
            User.objects.select_for_update()
            .filter(
                **{api_settings.USER_ID_FIELD: refresh[api_settings.USER_ID_CLAIM]},
            )
            .first()
        )
        if not user or not verified_profile(user):
            raise InvalidToken("Account is unavailable.")
        # SimpleJWT revalidates the token after taking the account lock.
        return super().validate(attrs)


class RefreshView(TokenRefreshView):
    serializer_class = EligibleRefreshSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LogoutView(GenericAPIView):
    serializer_class = RefreshInput

    @extend_schema(responses={204: None})
    @transaction.atomic
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        User.objects.select_for_update().get(pk=request.user.pk)
        try:
            refresh = RefreshToken(serializer.validated_data["refresh"])
        except TokenError as exc:
            raise InvalidToken("Refresh token is invalid.") from exc
        if str(refresh[api_settings.USER_ID_CLAIM]) != str(
            getattr(request.user, api_settings.USER_ID_FIELD)
        ):
            raise InvalidToken("Refresh token is invalid.")
        refresh.blacklist()
        return Response(status=204)


class MeView(GenericAPIView):
    serializer_class = PublicUserSerializer

    def get(self, request):
        return Response(self.get_serializer(request.user.account).data)
