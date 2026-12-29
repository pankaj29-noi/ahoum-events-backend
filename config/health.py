from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.response import Response

HealthResult = inline_serializer("HealthResult", fields={"status": serializers.CharField()})


@extend_schema(responses=HealthResult)
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def health(request):
    return Response({"status": "ok"})


@extend_schema(responses={200: HealthResult, 503: HealthResult})
@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
def readiness(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        cache.get("health:readiness")
    except Exception:
        return Response({"status": "unavailable"}, status=503)
    return Response({"status": "ok"})
