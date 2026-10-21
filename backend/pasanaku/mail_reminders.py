"""The daily job behind `manage.py send_pasanaku_reminders`: e-mails and in-app notices about contributions and turns.

It reuses the calendar rules of the push reminders (`reminders.kind_for`): before the due date (if the group asks for it),
on the due date, and every day of delay (at most 7). The beneficiary of the round in progress gets one "your turn" e-mail.

Running it twice, or two copies at once, is safe: every message has a dedupe key (`<kind>:<contribution>:<day>`,
`turn:<round>`) protected by a unique constraint. It only reads dates: it never closes a round or changes a contribution.
"""

from datetime import date

from django.utils import timezone

from . import emails, inbox
from .models import Contribution, EmailLog, Group, Notification, ReminderLog, Round
from .reminders import kind_for, message_for


def pending_contributions():
    return (
        Contribution.objects.filter(round__group__status=Group.Status.ACTIVE, round__group__reminders_enabled=True, membership__is_active=True)
        .exclude(status=Contribution.Status.PAID)
        .exclude(round__status=Round.Status.CLOSED)
        .select_related("round__group", "round__beneficiary__user", "membership__user")
    )


def send_pasanaku_reminders(today: date | None = None, dry_run: bool = False) -> dict:
    today = today or timezone.localdate()
    stats = {"emails_sent": 0, "emails_skipped": 0, "no_email": 0, "disabled": 0, "failed": 0, "notifications": 0, "would_send": 0}

    def count(result: str) -> None:
        stats[{"sent": "emails_sent", "duplicate": "emails_skipped"}.get(result, result)] += 1

    for contribution in pending_contributions():
        kind = kind_for(contribution, today)
        if kind is None:
            continue
        late = kind == ReminderLog.Kind.LATE
        key = f"{'late' if late else 'due'}:{contribution.id}:{today.isoformat()}"
        if dry_run:
            stats["would_send"] += 1
            continue
        title, body = message_for(contribution, kind, today)
        created = inbox.payment_reminder(contribution, Notification.Type.PAYMENT_LATE if late else Notification.Type.PAYMENT_DUE, key, title, body)
        stats["notifications"] += 1 if created else 0
        count(emails.payment_reminder(contribution, EmailLog.Kind.PAYMENT_LATE if late else EmailLog.Kind.PAYMENT_DUE, key, today))

    turns = Round.objects.filter(group__status=Group.Status.ACTIVE, group__reminders_enabled=True, status=Round.Status.IN_PROGRESS).select_related("group", "beneficiary__user")
    for round_ in turns:
        if dry_run:
            stats["would_send"] += not EmailLog.objects.filter(recipient=round_.beneficiary.user, dedupe_key=f"turn:{round_.id}").exists()
            continue
        count(emails.turn_notice(round_))
    return stats
