"""Reminders about contributions, sent as push notifications. Meant to run once a day (cron): see `send_reminders`.

Each group decides whether it sends reminders and how many days ahead. Three kinds:
 - before: `reminder_days_before` days before the round date (if > 0),
 - due: on the round date,
 - late: every day after the round date while it is still unpaid (at most MAX_LATE_REMINDERS days).
A reminder is only recorded as sent if at least one phone accepted it, so a person who turns notifications on later still gets it.
"""

from datetime import date

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Contribution, Group, ReminderLog, Round
from .notifications import push_enabled, send_push

MAX_LATE_REMINDERS = 7


def kind_for(contribution: Contribution, today: date) -> str | None:
    group, due = contribution.round.group, contribution.round.scheduled_date
    days_left = (due - today).days
    if group.reminder_days_before > 0 and days_left == group.reminder_days_before:
        return ReminderLog.Kind.BEFORE
    if days_left == 0:
        return ReminderLog.Kind.DUE
    if -MAX_LATE_REMINDERS <= days_left < 0:
        return ReminderLog.Kind.LATE
    return None


def message_for(contribution: Contribution, kind: str, today: date) -> tuple[str, str]:
    group, due = contribution.round.group, contribution.round.scheduled_date
    amount = f"{contribution.amount:.2f} {group.currency}"
    if kind == ReminderLog.Kind.BEFORE:
        days = (due - today).days
        return "Recordatorio de tu aporte", f"{group.name}: tu aporte de {amount} vence en {days} {'día' if days == 1 else 'días'} ({due:%d/%m})."
    if kind == ReminderLog.Kind.DUE:
        return "Hoy vence tu aporte", f"{group.name}: tu aporte de {amount} vence hoy."
    days_late = (today - due).days
    body = f"{group.name}: llevas {days_late} {'día' if days_late == 1 else 'días'} de retraso con tu aporte de {amount}."
    if contribution.late_fee > 0:
        body += f" Multa acumulada: {contribution.late_fee:.2f} {group.currency}."
    return "Aporte retrasado", body


def send_due_reminders(today: date | None = None) -> dict:
    """Sends today's reminders. Returns {"sent": n, "no_phone": n, "skipped": n}."""
    today = today or timezone.localdate()
    stats = {"sent": 0, "no_phone": 0, "skipped": 0}
    if not push_enabled():
        return stats
    pending = (
        Contribution.objects.filter(
            round__group__status=Group.Status.ACTIVE,
            round__group__reminders_enabled=True,
            membership__is_active=True,
        )
        .exclude(status=Contribution.Status.PAID)
        .exclude(round__status=Round.Status.CLOSED)
        .select_related("round__group", "membership__user")
    )
    for contribution in pending:
        kind = kind_for(contribution, today)
        if kind is None:
            continue
        if ReminderLog.objects.filter(contribution=contribution, kind=kind, sent_on=today).exists():
            stats["skipped"] += 1
            continue
        title, body = message_for(contribution, kind, today)
        delivered = send_push(contribution.membership.user, title, body, url=f"/groups/{contribution.round.group_id}")
        if not delivered:
            stats["no_phone"] += 1
            continue
        try:
            with transaction.atomic():
                ReminderLog.objects.create(contribution=contribution, kind=kind, sent_on=today)
        except IntegrityError:  # another run recorded it at the same time
            pass
        stats["sent"] += 1
    return stats
