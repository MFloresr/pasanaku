"""Admin panel (/admin/, or whatever ADMIN_URL says): for whoever runs the platform, not for group admins.

Create the first account with `python manage.py createsuperuser`. Group admins never need this panel: they work in the app.
"""

from django.contrib import admin, messages
from django.utils import timezone

from . import services
from .models import ActivityLog, Contribution, EmailLog, Group, Membership, Notification, PushSubscription, ReminderLog, Round
from .notifications import push_enabled, send_push

admin.site.site_header = "Pasanaku · administración"
admin.site.site_title = "Pasanaku"
admin.site.index_title = "Panel de administración"


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    autocomplete_fields = ["user"]
    fields = ["user", "order", "is_active", "joined_at"]
    readonly_fields = ["joined_at"]


class ContributionInline(admin.TabularInline):
    model = Contribution
    extra = 0
    can_delete = False
    fields = ["membership", "amount", "status", "paid_at", "late_fee", "fee_status"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ["name", "admin", "status", "amount_label", "frequency", "participants", "late_fee_label", "reminders_enabled", "created_at"]
    list_filter = ["status", "frequency", "late_fee_mode", "reminders_enabled", "currency"]
    search_fields = ["name", "invite_code", "admin__username", "admin__email"]
    date_hierarchy = "created_at"
    autocomplete_fields = ["admin"]
    readonly_fields = ["invite_code", "created_at"]
    inlines = [MembershipInline]

    def has_add_permission(self, request):
        return False  # a group is created in the app: it needs its invite code, its first participant and the rules checked

    fieldsets = [
        ("General", {"fields": ["name", "description", "admin", "status", "invite_code", "max_participants", "created_at"]}),
        ("Aportes", {"fields": ["amount", "currency", "frequency", "start_date", "allows_self_payment"]}),
        ("Multas por retraso", {"fields": ["late_fee_mode", "late_fee_value", "late_fee_grace_days", "late_fee_cap"]}),
        ("Recordatorios", {"fields": ["reminders_enabled", "reminder_days_before"]}),
    ]

    @admin.display(description="aporte")
    def amount_label(self, group):
        return f"{group.amount} {group.currency}"

    @admin.display(description="participantes")
    def participants(self, group):
        return f"{group.memberships.filter(is_active=True).count()}/{group.max_participants}"

    @admin.display(description="multa")
    def late_fee_label(self, group):
        if group.late_fee_mode == Group.LateFeeMode.NONE:
            return "—"
        unit = "%" if group.late_fee_mode == Group.LateFeeMode.PERCENT else f" {group.currency}"
        return f"{group.get_late_fee_mode_display()}: {group.late_fee_value}{unit}"


@admin.register(Round)
class RoundAdmin(admin.ModelAdmin):
    list_display = ["__str__", "group", "beneficiary", "scheduled_date", "status", "closed_at"]
    list_filter = ["status", "group"]
    search_fields = ["group__name", "beneficiary__user__username"]
    date_hierarchy = "scheduled_date"
    inlines = [ContributionInline]

    def has_add_permission(self, request):
        return False  # the rounds are generated when the pasanaku starts


@admin.register(Contribution)
class ContributionAdmin(admin.ModelAdmin):
    list_display = ["membership", "group", "round_number", "amount", "status", "late_fee", "fee_status", "paid_at"]
    list_filter = ["status", "fee_status", "round__group"]
    search_fields = ["membership__user__username", "round__group__name"]
    list_select_related = ["membership__user", "round__group"]
    readonly_fields = ["round", "membership", "amount", "recorded_by"]
    actions = ["mark_paid", "collect_fees", "waive_fees"]

    def has_add_permission(self, request):
        return False  # the contributions are generated when the pasanaku starts

    @admin.display(description="grupo", ordering="round__group__name")
    def group(self, contribution):
        return contribution.round.group

    @admin.display(description="ronda", ordering="round__number")
    def round_number(self, contribution):
        return contribution.round.number

    @admin.action(description="Marcar los aportes seleccionados como pagados")
    def mark_paid(self, request, queryset):
        done = 0
        for c in queryset.select_related("round__group").exclude(status=Contribution.Status.PAID):
            if c.round.group.status != Group.Status.ACTIVE or c.round.status == Round.Status.CLOSED:
                continue  # closed rounds and groups that are not running are frozen
            c.status, c.paid_at, c.recorded_by = Contribution.Status.PAID, timezone.now(), request.user
            services.assess_fee(c, timezone.localdate(c.paid_at))
            c.save(update_fields=["status", "paid_at", "recorded_by", "late_fee", "fee_status"])
            services.log(c.round.group, request.user, "contribution_updated", f"{c.membership.user.get_username()} · ronda {c.round.number} · pagado (panel de administración)")
            done += 1
        self.message_user(request, f"{done} aportes marcados como pagados. Las rondas cerradas y los grupos que no están en marcha no se tocan.", messages.SUCCESS if done else messages.WARNING)

    def _set_fee(self, request, queryset, new_status, label):
        done = 0
        for c in queryset.select_related("round__group"):
            if c.fee_status in (Contribution.FeeStatus.NONE, new_status):
                continue
            c.fee_status = new_status
            c.save(update_fields=["fee_status"])
            services.log(c.round.group, request.user, "fee_updated", f"{c.membership.user.get_username()} · ronda {c.round.number} · {new_status} (panel de administración)")
            done += 1
        self.message_user(request, f"{done} multas {label}.", messages.SUCCESS if done else messages.WARNING)

    @admin.action(description="Marcar las multas seleccionadas como cobradas")
    def collect_fees(self, request, queryset):
        self._set_fee(request, queryset, Contribution.FeeStatus.COLLECTED, "marcadas como cobradas")

    @admin.action(description="Perdonar las multas seleccionadas")
    def waive_fees(self, request, queryset):
        self._set_fee(request, queryset, Contribution.FeeStatus.WAIVED, "perdonadas")


@admin.register(PushSubscription)
class PushSubscriptionAdmin(admin.ModelAdmin):
    list_display = ["user", "user_agent", "created_at"]
    search_fields = ["user__username", "user_agent"]
    readonly_fields = ["user", "endpoint", "p256dh", "auth", "user_agent", "created_at"]
    actions = ["send_test"]

    def has_add_permission(self, request):
        return False

    @admin.action(description="Enviar un aviso de prueba a los móviles seleccionados")
    def send_test(self, request, queryset):
        if not push_enabled():
            self.message_user(request, "Los recordatorios no están configurados: faltan las claves VAPID (generate_vapid_keys).", messages.ERROR)
            return
        sent = sum(send_push(user, "Pasanaku", "Aviso de prueba desde el panel de administración.") for user in {s.user for s in queryset})
        self.message_user(request, f"{sent} avisos enviados.", messages.SUCCESS if sent else messages.WARNING)


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = ["contribution", "kind", "sent_on"]
    list_filter = ["kind", "sent_on"]
    search_fields = ["contribution__membership__user__username"]
    readonly_fields = ["contribution", "kind", "sent_on"]

    def has_add_permission(self, request):
        return False


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    """The activity record is evidence: it can be read here, never edited or added to."""

    list_display = ["created_at", "group", "user", "action", "detail"]
    list_filter = ["action", "group"]
    search_fields = ["detail", "user__username", "group__name"]
    date_hierarchy = "created_at"
    readonly_fields = ["group", "user", "action", "detail", "created_at"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["created_at", "recipient", "type", "title", "is_read"]
    list_filter = ["type", "is_read"]
    search_fields = ["recipient__username", "title", "message"]
    readonly_fields = ["recipient", "group", "round", "type", "title", "message", "dedupe_key", "is_read", "created_at", "read_at"]

    def has_add_permission(self, request):
        return False


@admin.register(EmailLog)
class EmailLogAdmin(admin.ModelAdmin):
    list_display = ["sent_at", "recipient", "kind", "group"]
    list_filter = ["kind"]
    search_fields = ["recipient__username", "group__name"]
    readonly_fields = ["recipient", "group", "round", "kind", "dedupe_key", "sent_at"]

    def has_add_permission(self, request):
        return False
