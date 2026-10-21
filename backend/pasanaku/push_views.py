"""Endpoints to turn reminders on or off on a phone (Web Push)."""

from django.conf import settings
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from .exceptions import BusinessRuleError
from .models import PushSubscription
from .notifications import push_enabled, send_push
from .serializers import PushSubscribeSerializer, PushUnsubscribeSerializer

MAX_DEVICES = 10


class PushKeyView(APIView):
    """The server's public key, which the phone needs to subscribe. `enabled` is false until the keys are configured."""

    def get(self, request):
        return Response({"enabled": push_enabled(), "public_key": settings.VAPID_PUBLIC_KEY if push_enabled() else None})


class PushSubscribeView(APIView):
    def post(self, request):
        if not push_enabled():
            raise BusinessRuleError("Los recordatorios no están configurados en este servidor.", status_code=503, code="push_disabled")
        serializer = PushSubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        mine = PushSubscription.objects.filter(user=request.user)
        if not mine.filter(endpoint=data["endpoint"]).exists() and mine.count() >= MAX_DEVICES:
            raise BusinessRuleError(f"Ya tienes {MAX_DEVICES} móviles con recordatorios. Desactiva alguno primero.", code="too_many_devices")
        # The same phone can change hands: the subscription follows whoever turned it on last
        PushSubscription.objects.update_or_create(
            endpoint=data["endpoint"],
            defaults={"user": request.user, "p256dh": data["keys"]["p256dh"], "auth": data["keys"]["auth"], "user_agent": request.headers.get("User-Agent", "")[:200]},
        )
        return Response(status=status.HTTP_201_CREATED)


class PushUnsubscribeView(APIView):
    def post(self, request):
        serializer = PushUnsubscribeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        PushSubscription.objects.filter(user=request.user, endpoint=serializer.validated_data["endpoint"]).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PushDevicesView(APIView):
    """The phones of the user that have reminders on (just enough to show which one is this)."""

    def get(self, request):
        return Response([{"id": s.id, "endpoint": s.endpoint, "device": s.user_agent, "created_at": s.created_at} for s in PushSubscription.objects.filter(user=request.user)])


class PushTestView(APIView):
    """Sends a test notification to the user's phones."""

    def post(self, request):
        if not push_enabled():
            raise BusinessRuleError("Los recordatorios no están configurados en este servidor.", status_code=503, code="push_disabled")
        sent = send_push(request.user, "Pasanaku", "¡Funciona! Así te avisaremos de tus aportes.", url="/dashboard")
        return Response({"sent": sent})
