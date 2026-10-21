"""The bell of the app. Everything is filtered by `recipient=request.user`: nobody can read or touch someone else's notices."""

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    group = serializers.IntegerField(source="group_id", read_only=True)
    round = serializers.IntegerField(source="round_id", read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "type", "title", "message", "group", "round", "is_read", "created_at", "read_at"]
        read_only_fields = fields


class NotificationPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 50


def mine(request):
    return Notification.objects.filter(recipient=request.user)


class NotificationListView(APIView):
    def get(self, request):
        queryset = mine(request)
        if request.query_params.get("unread") in ("1", "true"):
            queryset = queryset.filter(is_read=False)
        paginator = NotificationPagination()
        page = paginator.paginate_queryset(queryset.select_related("group"), request, view=self)
        return paginator.get_paginated_response(NotificationSerializer(page, many=True).data)


class UnreadCountView(APIView):
    def get(self, request):
        return Response({"count": mine(request).filter(is_read=False).count()})


class MarkReadView(APIView):
    def post(self, request, pk):
        notification = mine(request).filter(pk=pk).first()
        if notification is None:  # someone else's notice looks exactly like one that does not exist
            return Response({"detail": "No encontrado.", "code": "not_found"}, status=status.HTTP_404_NOT_FOUND)
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at"])
        return Response(NotificationSerializer(notification).data)


class MarkAllReadView(APIView):
    def post(self, request):
        updated = mine(request).filter(is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"updated": updated})
