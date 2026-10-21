"""Pasanaku models. The app only organises turns and records contributions: it never handles real money."""

from django.conf import settings
from django.db import models

User = settings.AUTH_USER_MODEL


class Group(models.Model):
    class Frequency(models.TextChoices):
        WEEKLY = "semanal", "Semanal"
        BIWEEKLY = "quincenal", "Quincenal"
        MONTHLY = "mensual", "Mensual"

    class Status(models.TextChoices):
        DRAFT = "borrador", "Borrador"
        ACTIVE = "activo", "Activo"
        FINISHED = "finalizado", "Finalizado"
        CANCELLED = "cancelado", "Cancelado"

    name = models.CharField(max_length=80)
    description = models.CharField(max_length=300, blank=True)
    admin = models.ForeignKey(User, on_delete=models.PROTECT, related_name="administered_groups")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    frequency = models.CharField(max_length=10, choices=Frequency.choices)
    start_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    invite_code = models.CharField(max_length=12, unique=True)
    max_participants = models.PositiveSmallIntegerField()
    allows_self_payment = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class Membership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships")
    order = models.PositiveSmallIntegerField(null=True, blank=True)  # collection order; set when the order is defined
    joined_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "group"], name="unique_membership")]
        ordering = ["order", "joined_at"]

    def __str__(self):
        return f"{self.user} in {self.group}"


class Round(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        IN_PROGRESS = "en_curso", "En curso"
        CLOSED = "cerrada", "Cerrada"

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="rounds")
    number = models.PositiveSmallIntegerField()
    beneficiary = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="rounds_to_collect")
    scheduled_date = models.DateField()
    closed_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # Set when the round closes: whoever collected it
    collector = models.ForeignKey(Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="collected_rounds")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "number"], name="unique_round_number")]
        ordering = ["group", "number"]

    def __str__(self):
        return f"Round {self.number} of {self.group}"


class Contribution(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        PAID = "pagado", "Pagado"
        LATE = "retrasado", "Retrasado"

    round = models.ForeignKey(Round, on_delete=models.CASCADE, related_name="contributions")
    membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="contributions")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    recorded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="recorded_contributions")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["round", "membership"], name="unique_contribution")]
        ordering = ["round", "membership__order", "membership__joined_at"]

    def __str__(self):
        return f"{self.membership} · round {self.round.number} · {self.status}"


class ActivityLog(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="activity")
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="activity")
    action = models.CharField(max_length=40)
    detail = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
