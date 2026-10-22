import re
from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from .models import ActivityLog, Contribution, Group, Membership, Round

MAX_AMOUNT = Decimal("1000000")
MAX_PARTICIPANTS = 50
CURRENCY_RE = re.compile(r"^[A-Z]{3}$")


class UserBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    username = serializers.CharField()
    display_name = serializers.SerializerMethodField()

    def get_display_name(self, user) -> str:
        return user.first_name or user.username


class MembershipSerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "user", "order", "joined_at"]


class ContributionSerializer(serializers.ModelSerializer):
    membership = MembershipSerializer(read_only=True)
    recorded_by = UserBriefSerializer(read_only=True)

    class Meta:
        model = Contribution
        fields = ["id", "round", "membership", "amount", "status", "paid_at", "recorded_by", "late_fee", "fee_status"]
        read_only_fields = fields


class ContributionUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Contribution.Status.choices)


class FeeStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[(Contribution.FeeStatus.PENDING, "pendiente"), (Contribution.FeeStatus.COLLECTED, "cobrada"), (Contribution.FeeStatus.WAIVED, "perdonada")])


class RoundSerializer(serializers.ModelSerializer):
    beneficiary = MembershipSerializer(read_only=True)
    collector = MembershipSerializer(read_only=True)
    contributions = ContributionSerializer(many=True, read_only=True)
    paid_count = serializers.SerializerMethodField()
    total_count = serializers.SerializerMethodField()
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Round
        fields = [
            "id", "group", "number", "beneficiary", "collector", "scheduled_date", "closed_at", "status",
            "paid_count", "total_count", "total_amount", "contributions",
        ]
        read_only_fields = fields

    def get_paid_count(self, round_) -> int:
        return sum(1 for c in round_.contributions.all() if c.status == Contribution.Status.PAID)

    def get_total_count(self, round_) -> int:
        return len(round_.contributions.all())

    def get_total_amount(self, round_) -> str:
        return str(sum((c.amount for c in round_.contributions.all()), Decimal("0")))


class GroupSerializer(serializers.ModelSerializer):
    """Read representation. The invite code is only shown to the admin."""

    members = serializers.SerializerMethodField()
    is_admin = serializers.SerializerMethodField()
    my_membership_id = serializers.SerializerMethodField()
    admin = UserBriefSerializer(read_only=True)
    current_round = serializers.SerializerMethodField()
    rounds_total = serializers.SerializerMethodField()
    members_count = serializers.SerializerMethodField()
    invite_code = serializers.SerializerMethodField()
    fees_pending_total = serializers.SerializerMethodField()
    fees_collected_total = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = [
            "id", "name", "description", "admin", "amount", "currency", "frequency", "start_date", "status", "invite_code",
            "max_participants", "allows_self_payment", "created_at", "is_admin", "my_membership_id", "members", "members_count",
            "rounds_total", "current_round",
            "late_fee_mode", "late_fee_value", "late_fee_grace_days", "late_fee_cap", "reminders_enabled", "reminder_days_before",
            "fees_pending_total", "fees_collected_total",
        ]
        read_only_fields = fields

    def _members(self, group):
        return [m for m in group.memberships.all() if m.is_active]

    def get_members(self, group):
        return MembershipSerializer(self._members(group), many=True).data

    def get_members_count(self, group) -> int:
        return len(self._members(group))

    def get_is_admin(self, group) -> bool:
        return group.admin_id == self.context["request"].user.id

    def get_my_membership_id(self, group):
        user_id = self.context["request"].user.id
        return next((m.id for m in self._members(group) if m.user_id == user_id), None)

    def get_invite_code(self, group):
        return group.invite_code if self.get_is_admin(group) else None

    def _fees(self, group, fee_status) -> str:
        total = sum((c.late_fee for r in group.rounds.all() for c in r.contributions.all() if c.fee_status == fee_status), Decimal("0"))
        return f"{total:.2f}"

    def get_fees_pending_total(self, group) -> str:
        return self._fees(group, Contribution.FeeStatus.PENDING)

    def get_fees_collected_total(self, group) -> str:
        return self._fees(group, Contribution.FeeStatus.COLLECTED)

    def get_rounds_total(self, group) -> int:
        return len(group.rounds.all())

    def get_current_round(self, group):
        current = next((r for r in group.rounds.all() if r.status == Round.Status.IN_PROGRESS), None)
        return RoundSerializer(current, context=self.context).data if current else None


class ActivitySerializer(serializers.ModelSerializer):
    user = UserBriefSerializer(read_only=True)

    class Meta:
        model = ActivityLog
        fields = ["id", "user", "action", "detail", "created_at"]
        read_only_fields = fields


class GroupWriteSerializer(serializers.ModelSerializer):
    """Create (everything) and edit (the fixed terms only while the group is a draft)."""

    TERMS_FIELDS = ("amount", "currency", "frequency", "start_date", "max_participants", "late_fee_mode", "late_fee_value", "late_fee_grace_days", "late_fee_cap")

    class Meta:
        model = Group
        fields = [
            "name", "description", "amount", "currency", "frequency", "start_date", "max_participants", "allows_self_payment",
            "late_fee_mode", "late_fee_value", "late_fee_grace_days", "late_fee_cap", "reminders_enabled", "reminder_days_before",
        ]
        extra_kwargs = {
            "description": {"required": False}, "currency": {"required": False}, "allows_self_payment": {"required": False},
            "late_fee_mode": {"required": False}, "late_fee_value": {"required": False}, "late_fee_grace_days": {"required": False}, "late_fee_cap": {"required": False, "allow_null": True},
            "reminders_enabled": {"required": False}, "reminder_days_before": {"required": False},
        }

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("El nombre debe tener al menos 3 caracteres.")
        return value

    def validate_amount(self, value):
        if value <= 0 or value > MAX_AMOUNT:
            raise serializers.ValidationError(f"El importe debe ser mayor que 0 y no superar {MAX_AMOUNT:,.0f}.")
        return value

    def validate_currency(self, value):
        value = value.strip().upper()
        if not CURRENCY_RE.match(value):
            raise serializers.ValidationError("La moneda debe ser un código de 3 letras, por ejemplo EUR.")
        return value

    def validate_max_participants(self, value):
        if not 2 <= value <= MAX_PARTICIPANTS:
            raise serializers.ValidationError(f"El número de participantes debe estar entre 2 y {MAX_PARTICIPANTS}.")
        return value

    def validate_late_fee_value(self, value):
        if value < 0 or value > MAX_AMOUNT:
            raise serializers.ValidationError(f"El valor de la multa debe estar entre 0 y {MAX_AMOUNT:,.0f}.")
        return value

    def validate_late_fee_grace_days(self, value):
        if value > 30:
            raise serializers.ValidationError("Los días de gracia no pueden pasar de 30.")
        return value

    def validate_late_fee_cap(self, value):
        if value is not None and (value <= 0 or value > MAX_AMOUNT):
            raise serializers.ValidationError("El máximo de la multa debe ser mayor que 0.")
        return value

    def validate_reminder_days_before(self, value):
        if value > 14:
            raise serializers.ValidationError("Los recordatorios pueden anticiparse como mucho 14 días.")
        return value

    def validate_start_date(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("La fecha de inicio no puede estar en el pasado.")
        return value

    def validate(self, attrs):
        group = self.instance
        if group is not None:
            fixed = [f for f in self.TERMS_FIELDS if f in attrs and getattr(group, f) != attrs[f]]
            if fixed and group.status != Group.Status.DRAFT:
                raise serializers.ValidationError("Las condiciones del pasanaku no se pueden cambiar una vez iniciado.")
            members = sum(1 for m in group.memberships.all() if m.is_active)
            if "max_participants" in attrs and attrs["max_participants"] < members:
                raise serializers.ValidationError({"max_participants": f"Ya hay {members} participantes en el grupo."})
        self._check_late_fee(attrs)
        return attrs

    def _check_late_fee(self, attrs):
        """The late-fee rules must make sense together (mode, value, cap), counting what the group already has."""
        keys = ("late_fee_mode", "late_fee_value", "late_fee_cap")
        current = {k: getattr(self.instance, k) for k in keys} if self.instance else {"late_fee_mode": Group.LateFeeMode.NONE, "late_fee_value": Decimal("0"), "late_fee_cap": None}
        mode, value, cap = (attrs.get(k, current[k]) for k in keys)
        if mode == Group.LateFeeMode.NONE:
            attrs.update(late_fee_value=Decimal("0"), late_fee_cap=None)  # no fee: nothing else to remember
            return
        if value <= 0:
            raise serializers.ValidationError({"late_fee_value": "Indica cuánto es la multa."})
        if mode == Group.LateFeeMode.PERCENT and value > 100:
            raise serializers.ValidationError({"late_fee_value": "Un porcentaje no puede pasar de 100."})


class JoinSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)


class PushKeysSerializer(serializers.Serializer):
    p256dh = serializers.CharField(max_length=200)
    auth = serializers.CharField(max_length=100)


class PushSubscribeSerializer(serializers.Serializer):
    endpoint = serializers.URLField(max_length=600)
    keys = PushKeysSerializer()

    def validate_endpoint(self, value):
        if not value.startswith("https://"):
            raise serializers.ValidationError("La dirección del servicio push debe ser https.")
        return value


class PushUnsubscribeSerializer(serializers.Serializer):
    endpoint = serializers.URLField(max_length=600)


class StartSerializer(serializers.Serializer):
    order_mode = serializers.ChoiceField(choices=[("random", "random"), ("manual", "manual")], default="random")


class RemoveMemberSerializer(serializers.Serializer):
    membership = serializers.IntegerField(min_value=1)


class OrderSerializer(serializers.Serializer):
    memberships = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=MAX_PARTICIPANTS)
