from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Enrollment, Event, UserProfile


class StrictFields:
    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            unknown = data.keys() - self.fields.keys()
            if unknown:
                raise serializers.ValidationError(
                    {key: ["Unknown or read-only field."] for key in sorted(unknown)}
                )
        return super().to_internal_value(data)


class EmailSerializer(StrictFields, serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        return value.lower()


class LoginSerializer(EmailSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)


class SignupSerializer(LoginSerializer):
    role = serializers.ChoiceField(choices=UserProfile.Role.choices)

    def validate(self, attrs):
        try:
            validate_password(attrs["password"], user=get_user_model()(email=attrs["email"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs


class VerifySerializer(EmailSerializer):
    otp = serializers.RegexField(r"\A[0-9]{6}\Z", trim_whitespace=False)


class EventSerializer(StrictFields, serializers.ModelSerializer):
    capacity = serializers.IntegerField(
        min_value=1, max_value=2147483647, allow_null=True, required=False
    )

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            protected = set(data) & set(self.Meta.read_only_fields)
            if protected:
                raise serializers.ValidationError(
                    {key: ["Read-only field."] for key in sorted(protected)}
                )
        return super().to_internal_value(data)

    class Meta:
        model = Event
        fields = (
            "id",
            "title",
            "description",
            "language",
            "location",
            "starts_at",
            "ends_at",
            "capacity",
            "created_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def validate(self, attrs):
        starts = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if starts and ends and ends <= starts:
            raise serializers.ValidationError({"ends_at": "Must be after starts_at."})
        from django.utils import timezone

        if "starts_at" in attrs and starts <= timezone.now():
            raise serializers.ValidationError({"starts_at": "Must be in the future."})
        return attrs


class OwnedEventSerializer(EventSerializer):
    total_enrollments = serializers.IntegerField(read_only=True)
    available_seats = serializers.SerializerMethodField()

    class Meta(EventSerializer.Meta):
        fields = EventSerializer.Meta.fields + ("total_enrollments", "available_seats")

    def get_available_seats(self, obj) -> int | None:
        return None if obj.capacity is None else obj.capacity - obj.total_enrollments


class EnrollmentSerializer(serializers.ModelSerializer):
    event = EventSerializer(read_only=True)

    class Meta:
        model = Enrollment
        fields = ("id", "event", "status", "enrolled_at", "canceled_at", "created_at", "updated_at")
