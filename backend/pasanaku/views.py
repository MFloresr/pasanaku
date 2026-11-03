from decimal import Decimal

from django.db.models import Prefetch, Sum
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from . import exports, services
from .models import ActivityLog, Contribution, Group, Membership, Round
from .serializers import (
    ActivitySerializer,
    ContributionSerializer,
    ContributionUpdateSerializer,
    FeeStatusSerializer,
    GroupSerializer,
    GroupWriteSerializer,
    JoinSerializer,
    OrderSerializer,
    RemoveMemberSerializer,
    RoundSerializer,
    StartSerializer,
)

ACTIVITY_LIMIT = 200


def money(value) -> str:
    """Amounts travel as text with two decimals, like the DecimalFields of the other endpoints."""
    return f"{Decimal(value):.2f}"


def rounds_queryset():
    contributions = Contribution.objects.select_related("membership__user", "recorded_by")
    return Round.objects.select_related("beneficiary__user", "collector__user").prefetch_related(
        Prefetch("contributions", queryset=contributions)
    )


class GroupViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """Groups the user belongs to. Anyone else gets a 404, so group ids cannot be probed."""

    http_method_names = ["get", "post", "patch", "head", "options"]
    throttle_scope = None  # only the export actions set one

    def get_queryset(self):
        return (
            Group.objects.filter(memberships__user=self.request.user, memberships__is_active=True)
            .select_related("admin")
            .prefetch_related(Prefetch("memberships", queryset=Membership.objects.select_related("user")), Prefetch("rounds", queryset=rounds_queryset()))
            .distinct()
        )

    def get_serializer_class(self):
        return GroupWriteSerializer if self.action in ("create", "partial_update", "update") else GroupSerializer

    def respond(self, group, status_code=status.HTTP_200_OK):
        group = self.get_queryset().get(pk=group.pk)
        return Response(GroupSerializer(group, context={"request": self.request}).data, status=status_code)

    def create(self, request, *args, **kwargs):
        serializer = GroupWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = services.create_group(request.user, serializer.validated_data)
        return self.respond(group, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        group = self.get_object()
        services.require_admin(group, request.user)
        serializer = GroupWriteSerializer(group, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        services.log(group, request.user, "group_updated", ", ".join(serializer.validated_data) or "")
        return self.respond(group)

    @action(detail=True, methods=["post"], url_path="invite-code")
    def invite_code(self, request, pk=None):
        group = services.regenerate_invite_code(self.get_object(), request.user)
        return self.respond(group)

    @action(detail=False, methods=["post"])
    def join(self, request):
        serializer = JoinSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = services.join_group(request.user, serializer.validated_data["code"])
        return self.respond(group)

    @action(detail=True, methods=["post"])
    def start(self, request, pk=None):
        serializer = StartSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = services.start_group(self.get_object(), request.user, serializer.validated_data["order_mode"])
        return self.respond(group)

    @action(detail=True, methods=["post"])
    def order(self, request, pk=None):
        serializer = OrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = services.set_order(self.get_object(), request.user, serializer.validated_data["memberships"])
        return self.respond(group)

    @action(detail=True, methods=["post"], url_path="remove-member")
    def remove_member(self, request, pk=None):
        serializer = RemoveMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = services.remove_member(self.get_object(), request.user, serializer.validated_data["membership"])
        return self.respond(group)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        group = services.cancel_group(self.get_object(), request.user)
        return self.respond(group)

    @action(detail=True, methods=["post"])
    def leave(self, request, pk=None):
        services.leave_group(self.get_object(), request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    def rounds(self, request, pk=None):
        group = self.get_object()
        rounds = rounds_queryset().filter(group=group)
        return Response(RoundSerializer(rounds, many=True, context={"request": request}).data)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        """Every round with its beneficiary, contributions, dates and status."""
        group = self.get_object()
        rounds = rounds_queryset().filter(group=group)
        return Response(
            {
                "group": {"id": group.id, "name": group.name, "amount": group.amount, "currency": group.currency, "status": group.status},
                "rounds": RoundSerializer(rounds, many=True, context={"request": request}).data,
            }
        )

    def _export(self, request, kind):
        group = self.get_object()
        filters = exports.parse_filters(request.query_params)
        services.log(group, request.user, "history_exported", f"{kind.upper()}" + (f" ({filters.describe()})" if filters.describe() else ""))
        if kind == "csv":
            return exports.csv_response(group, filters)
        return exports.pdf_response(group, filters, request.user)

    @action(detail=True, methods=["get"], url_path="export/csv", throttle_classes=[ScopedRateThrottle], throttle_scope="export")
    def export_csv(self, request, pk=None):
        """The group's history as a spreadsheet (every member can; the group is looked up among their own)."""
        return self._export(request, "csv")

    @action(detail=True, methods=["get"], url_path="export/pdf", throttle_classes=[ScopedRateThrottle], throttle_scope="export")
    def export_pdf(self, request, pk=None):
        return self._export(request, "pdf")

    @action(detail=True, methods=["get"])
    def activity(self, request, pk=None):
        group = self.get_object()
        logs = ActivityLog.objects.filter(group=group).select_related("user")[:ACTIVITY_LIMIT]
        return Response(ActivitySerializer(logs, many=True).data)


class RoundViewSet(mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = RoundSerializer

    def get_queryset(self):
        return rounds_queryset().filter(group__memberships__user=self.request.user, group__memberships__is_active=True).distinct()

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        round_ = services.close_round(self.get_object(), request.user)
        round_ = self.get_queryset().get(pk=round_.pk)
        return Response(RoundSerializer(round_, context={"request": request}).data)


class ContributionViewSet(mixins.UpdateModelMixin, viewsets.GenericViewSet):
    http_method_names = ["patch", "post", "head", "options"]  # post: only the /fee/ action
    serializer_class = ContributionUpdateSerializer

    def get_queryset(self):
        return (
            Contribution.objects.filter(round__group__memberships__user=self.request.user, round__group__memberships__is_active=True)
            .select_related("round__group", "membership__user")
            .distinct()
        )

    def partial_update(self, request, *args, **kwargs):
        contribution = self.get_object()
        serializer = ContributionUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.update_contribution(contribution, request.user, serializer.validated_data["status"])
        updated = Contribution.objects.select_related("membership__user", "recorded_by").get(pk=updated.pk)
        return Response(ContributionSerializer(updated).data)

    @action(detail=True, methods=["post"], url_path="fee")
    def fee(self, request, pk=None):
        """The admin marks the late fee as collected or waived (the app never moves the money)."""
        contribution = self.get_object()
        serializer = FeeStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = services.set_fee_status(contribution, request.user, serializer.validated_data["status"])
        updated = Contribution.objects.select_related("membership__user", "recorded_by").get(pk=updated.pk)
        return Response(ContributionSerializer(updated).data)


class DashboardView(APIView):
    """What the user has to pay and collect next, and the totals so far (recorded, not real money)."""

    def get(self, request):
        user = request.user
        memberships = Membership.objects.filter(user=user, is_active=True, group__status__in=[Group.Status.DRAFT, Group.Status.ACTIVE])
        active_groups = Group.objects.filter(pk__in=memberships.values("group"), status=Group.Status.ACTIVE).count()

        next_payment = (
            Contribution.objects.filter(membership__user=user, membership__is_active=True, round__status=Round.Status.IN_PROGRESS, round__group__status=Group.Status.ACTIVE)
            .exclude(status=Contribution.Status.PAID)
            .select_related("round__group")
            .order_by("round__scheduled_date")
            .first()
        )
        next_collection = (
            Round.objects.filter(beneficiary__user=user, group__status=Group.Status.ACTIVE)
            .exclude(status=Round.Status.CLOSED)
            .select_related("group")
            .order_by("scheduled_date")
            .first()
        )
        contributed = Contribution.objects.filter(membership__user=user, status=Contribution.Status.PAID).aggregate(total=Sum("amount"))["total"] or Decimal("0")
        received = Decimal("0")
        for round_ in Round.objects.filter(beneficiary__user=user, status=Round.Status.CLOSED).prefetch_related("contributions"):
            received += sum((c.amount for c in round_.contributions.all()), Decimal("0"))

        def group_ref(group):
            return {"id": group.id, "name": group.name, "currency": group.currency}

        fees = {}
        for c in Contribution.objects.filter(membership__user=user, fee_status=Contribution.FeeStatus.PENDING, round__group__status__in=[Group.Status.ACTIVE, Group.Status.FINISHED]).select_related("round__group"):
            entry = fees.setdefault(c.round.group_id, {"group": group_ref(c.round.group), "count": 0, "total": Decimal("0")})
            entry["count"] += 1
            entry["total"] += c.late_fee

        return Response(
            {
                "active_groups": active_groups,
                "next_payment": next_payment
                and {
                    "contribution_id": next_payment.id,
                    "group": group_ref(next_payment.round.group),
                    "round_number": next_payment.round.number,
                    "amount": money(next_payment.amount),
                    "due_date": next_payment.round.scheduled_date,
                    "status": next_payment.status,
                },
                "next_collection": next_collection
                and {
                    "group": group_ref(next_collection.group),
                    "round_number": next_collection.number,
                    "amount": money(next_collection.contributions.aggregate(total=Sum("amount"))["total"] or Decimal("0")),  # real pot: a member can pay double
                    "date": next_collection.scheduled_date,
                },
                "fees_pending": [{**e, "total": money(e["total"])} for e in fees.values()],
                "total_contributed": money(contributed),
                "total_received": money(received),
            }
        )
