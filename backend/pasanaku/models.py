"""Pasanaku models. The app only organises turns and records contributions: it never handles real money.

Field and model names are in English (code), the `verbose_name`s are in Spanish: they are what the admin panel shows.
"""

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

    class LateFeeMode(models.TextChoices):
        NONE = "ninguna", "Sin multa"
        FIXED = "fija", "Cantidad fija"
        PERCENT = "porcentaje", "Porcentaje del aporte"
        PER_DAY = "por_dia", "Cantidad por cada día de retraso"

    name = models.CharField("nombre", max_length=80)
    description = models.CharField("descripción", max_length=300, blank=True)
    admin = models.ForeignKey(User, on_delete=models.PROTECT, related_name="administered_groups", verbose_name="administrador")
    amount = models.DecimalField("aporte por ronda", max_digits=10, decimal_places=2)
    currency = models.CharField("moneda", max_length=3, default="EUR")
    frequency = models.CharField("frecuencia", max_length=10, choices=Frequency.choices)
    start_date = models.DateField("fecha de inicio")
    status = models.CharField("estado", max_length=12, choices=Status.choices, default=Status.DRAFT)
    invite_code = models.CharField("código de invitación", max_length=12, unique=True)
    max_participants = models.PositiveSmallIntegerField("máximo de participantes")
    allows_self_payment = models.BooleanField("cada participante marca su aporte", default=False)
    # Late fees: configured per group, fixed once the pasanaku starts so every participant knows the rules
    late_fee_mode = models.CharField("tipo de multa por retraso", max_length=12, choices=LateFeeMode.choices, default=LateFeeMode.NONE)
    late_fee_value = models.DecimalField("valor de la multa", max_digits=8, decimal_places=2, default=0, help_text="Cantidad (fija o por día) o porcentaje, según el tipo.")
    late_fee_grace_days = models.PositiveSmallIntegerField("días de gracia", default=0, help_text="Días después de la fecha de la ronda antes de que cuente el retraso.")
    late_fee_cap = models.DecimalField("máximo de la multa", max_digits=10, decimal_places=2, null=True, blank=True, help_text="Opcional: la multa nunca supera esta cantidad.")
    # Reminders (push notifications to the participants' phones)
    reminders_enabled = models.BooleanField("recordatorios activados", default=True)
    reminder_days_before = models.PositiveSmallIntegerField("días de antelación del recordatorio", default=2, help_text="0 = solo el día del vencimiento y los días de retraso.")
    created_at = models.DateTimeField("creado", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "grupo"
        verbose_name_plural = "grupos"

    def __str__(self):
        return self.name


class Membership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="memberships", verbose_name="usuario")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="memberships", verbose_name="grupo")
    order = models.PositiveSmallIntegerField("turno de cobro", null=True, blank=True)  # set when the order is defined
    joined_at = models.DateTimeField("se unió", auto_now_add=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "group"], name="unique_membership")]
        ordering = ["order", "joined_at"]
        verbose_name = "participante"
        verbose_name_plural = "participantes"

    def __str__(self):
        return f"{self.user} en {self.group}"


class Round(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        IN_PROGRESS = "en_curso", "En curso"
        CLOSED = "cerrada", "Cerrada"

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="rounds", verbose_name="grupo")
    number = models.PositiveSmallIntegerField("número")
    beneficiary = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="rounds_to_collect", verbose_name="beneficiario")
    scheduled_date = models.DateField("fecha prevista")
    closed_at = models.DateTimeField("cerrada el", null=True, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    # Set when the round closes: whoever collected it
    collector = models.ForeignKey(Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="collected_rounds", verbose_name="cobrador")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["group", "number"], name="unique_round_number")]
        ordering = ["group", "number"]
        verbose_name = "ronda"
        verbose_name_plural = "rondas"

    def __str__(self):
        return f"Ronda {self.number} de {self.group}"


class Contribution(models.Model):
    class Status(models.TextChoices):
        PENDING = "pendiente", "Pendiente"
        PAID = "pagado", "Pagado"
        LATE = "retrasado", "Retrasado"

    class FeeStatus(models.TextChoices):
        NONE = "sin_multa", "Sin multa"
        PENDING = "pendiente", "Multa pendiente"
        COLLECTED = "cobrada", "Multa cobrada"
        WAIVED = "perdonada", "Multa perdonada"

    round = models.ForeignKey(Round, on_delete=models.CASCADE, related_name="contributions", verbose_name="ronda")
    membership = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="contributions", verbose_name="participante")
    amount = models.DecimalField("importe", max_digits=10, decimal_places=2)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    paid_at = models.DateTimeField("pagado el", null=True, blank=True)
    recorded_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="recorded_contributions", verbose_name="registrado por")
    late_fee = models.DecimalField("multa por retraso", max_digits=10, decimal_places=2, default=0)
    fee_status = models.CharField("estado de la multa", max_length=10, choices=FeeStatus.choices, default=FeeStatus.NONE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["round", "membership"], name="unique_contribution")]
        ordering = ["round", "membership__order", "membership__joined_at"]
        verbose_name = "aporte"
        verbose_name_plural = "aportes"

    def __str__(self):
        return f"{self.membership} · ronda {self.round.number} · {self.status}"


class ActivityLog(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name="activity", verbose_name="grupo")
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name="activity", verbose_name="usuario")
    action = models.CharField("acción", max_length=40)
    detail = models.CharField("detalle", max_length=300, blank=True)
    created_at = models.DateTimeField("fecha", auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "registro de actividad"
        verbose_name_plural = "registro de actividad"


class PushSubscription(models.Model):
    """A phone (or browser) that accepted push notifications. The keys only serve to encrypt what we send to it."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="push_subscriptions", verbose_name="usuario")
    endpoint = models.URLField("dirección del servicio push", max_length=600, unique=True)
    p256dh = models.CharField("clave pública", max_length=200)
    auth = models.CharField("clave de autenticación", max_length=100)
    user_agent = models.CharField("dispositivo", max_length=200, blank=True)
    created_at = models.DateTimeField("activado el", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "suscripción push"
        verbose_name_plural = "suscripciones push"

    def __str__(self):
        return f"{self.user} · {self.user_agent or 'dispositivo'}"


class ReminderLog(models.Model):
    """Which reminders were already sent, so the daily job never repeats one."""

    class Kind(models.TextChoices):
        BEFORE = "previo", "Antes del vencimiento"
        DUE = "dia", "El día del vencimiento"
        LATE = "retraso", "Por retraso"

    contribution = models.ForeignKey(Contribution, on_delete=models.CASCADE, related_name="reminders", verbose_name="aporte")
    kind = models.CharField("tipo", max_length=10, choices=Kind.choices)
    sent_on = models.DateField("enviado el")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["contribution", "kind", "sent_on"], name="unique_reminder_per_day")]
        ordering = ["-sent_on", "-id"]
        verbose_name = "recordatorio enviado"
        verbose_name_plural = "recordatorios enviados"


class Notification(models.Model):
    """What a person sees in the bell of the app. Created by `inbox.py`; `dedupe_key` makes each event appear only once."""

    class Type(models.TextChoices):
        PAYMENT_DUE = "payment_due", "Aporte próximo a vencer"
        PAYMENT_LATE = "payment_late", "Aporte retrasado"
        PAYMENT_RECEIVED = "payment_received", "Aporte registrado"
        ROUND_CLOSED = "round_closed", "Ronda cerrada"
        TURN_ASSIGNED = "turn_assigned", "Turno asignado"
        GROUP_STARTED = "group_started", "Pasanaku iniciado"

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications", verbose_name="destinatario")
    group = models.ForeignKey(Group, null=True, blank=True, on_delete=models.CASCADE, related_name="notifications", verbose_name="grupo")
    round = models.ForeignKey(Round, null=True, blank=True, on_delete=models.CASCADE, related_name="notifications", verbose_name="ronda")
    type = models.CharField("tipo", max_length=20, choices=Type.choices)
    title = models.CharField("título", max_length=120)
    message = models.CharField("mensaje", max_length=300)
    dedupe_key = models.CharField("clave anti-duplicados", max_length=80)
    is_read = models.BooleanField("leída", default=False)
    created_at = models.DateTimeField("creada", auto_now_add=True)
    read_at = models.DateTimeField("leída el", null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["recipient", "dedupe_key"], name="unique_notification_per_event")]
        indexes = [models.Index(fields=["recipient", "is_read", "-created_at"])]
        ordering = ["-created_at", "-id"]
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"

    def __str__(self):
        return f"{self.recipient} · {self.title}"


class EmailLog(models.Model):
    """Which e-mails were already sent, so a repeated run of the reminder command never writes twice."""

    class Kind(models.TextChoices):
        PAYMENT_DUE = "payment_due", "Recordatorio de pago"
        PAYMENT_LATE = "payment_late", "Aporte retrasado"
        TURN = "turn", "Turno de cobro"
        ROUND_CLOSED = "round_closed", "Ronda cerrada"

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="email_logs", verbose_name="destinatario")
    group = models.ForeignKey(Group, null=True, blank=True, on_delete=models.CASCADE, related_name="email_logs", verbose_name="grupo")
    round = models.ForeignKey(Round, null=True, blank=True, on_delete=models.CASCADE, related_name="email_logs", verbose_name="ronda")
    kind = models.CharField("tipo", max_length=20, choices=Kind.choices)
    dedupe_key = models.CharField("clave anti-duplicados", max_length=80)
    sent_at = models.DateTimeField("enviado", auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["recipient", "dedupe_key"], name="unique_email_per_event")]
        ordering = ["-sent_at", "-id"]
        verbose_name = "correo enviado"
        verbose_name_plural = "correos enviados"
