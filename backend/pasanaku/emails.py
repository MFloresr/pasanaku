"""Transactional e-mails (Spanish, HTML + plain text). Links point to the app through FRONTEND_URL.

`send_once` writes an EmailLog row *before* sending, so two runs at the same time cannot both send; if sending fails
the row is removed and the next run tries again.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.template import Context
from django.template.loader import get_template, render_to_string
from django.utils import timezone

from .models import Contribution, EmailLog, Group, Round

logger = logging.getLogger(__name__)


def clean(text: str) -> str:
    return " ".join(str(text).split())  # a header never gets a line break


def app_url(path: str = "") -> str:
    return settings.FRONTEND_URL.rstrip("/") + path


def display(user) -> str:
    return user.first_name or user.username


def send_once(kind: str, recipient, key: str, subject: str, template: str, context: dict, group: Group | None = None, round_: Round | None = None) -> str:
    """Returns "sent", "duplicate", "no_email", "disabled" (no SMTP in production) or "failed"."""
    if not recipient.email:
        return "no_email"
    if not settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
        return "disabled"  # production without SMTP: do not pretend the mail went out (and do not log it as sent)
    try:
        with transaction.atomic():
            log = EmailLog.objects.create(recipient=recipient, group=group, round=round_, kind=kind, dedupe_key=key)
    except IntegrityError:
        return "duplicate"
    context = {"name": display(recipient), "group": group, "app_url": app_url(f"/groups/{group.id}" if group else ""), **context}
    try:
        message = EmailMultiAlternatives(
            subject=clean(subject),
            body=get_template(f"pasanaku/email/{template}.txt").template.render(Context(context, autoescape=False)),  # plain text: no HTML escaping
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[recipient.email],
        )
        message.attach_alternative(render_to_string(f"pasanaku/email/{template}.html", context), "text/html")
        message.send()
    except Exception:  # SMTP down, bad credentials...: never break the caller, and let the next run retry
        logger.exception("No se pudo enviar el correo %s al usuario %s", kind, recipient.pk)
        log.delete()
        return "failed"
    return "sent"


def round_context(round_: Round, amount=None) -> dict:
    group = round_.group
    members = group.memberships.filter(is_active=True).count()
    return {
        "round": round_,
        "due_date": round_.scheduled_date,
        "beneficiary": display(round_.beneficiary.user),
        "amount": f"{(amount if amount is not None else group.amount):.2f} {group.currency}",
        "total": f"{group.amount * members:.2f} {group.currency}",
    }


def payment_reminder(contribution: Contribution, kind: str, key: str, today) -> str:
    """`kind` is EmailLog.Kind.PAYMENT_DUE or PAYMENT_LATE."""
    round_ = contribution.round
    group = round_.group
    days_left = (round_.scheduled_date - today).days
    user = contribution.membership.user
    context = round_context(round_, contribution.amount)
    if kind == EmailLog.Kind.PAYMENT_LATE:
        days_late = -days_left
        fee = f"{contribution.late_fee:.2f} {group.currency}" if contribution.late_fee > 0 else ""
        context |= {"days_late": days_late, "days_word": "día" if days_late == 1 else "días", "fee": fee}
        return send_once(kind, user, key, f"Aporte retrasado en «{group.name}»", "payment_late", context, group, round_)
    when = "hoy" if days_left == 0 else f"en {days_left} {'día' if days_left == 1 else 'días'}"
    return send_once(kind, user, key, f"Tu aporte en «{group.name}» vence {when}", "payment_due", context | {"when": when}, group, round_)


def turn_notice(round_: Round) -> str:
    group = round_.group
    return send_once(EmailLog.Kind.TURN, round_.beneficiary.user, f"turn:{round_.id}", f"Es tu turno de cobro en «{group.name}»", "turn", round_context(round_), group, round_)


def round_closed_notice(round_: Round) -> None:
    group = round_.group
    context = round_context(round_) | {"closed_on": timezone.localdate()}
    for membership in group.memberships.filter(is_active=True).select_related("user"):
        send_once(EmailLog.Kind.ROUND_CLOSED, membership.user, f"closed:{round_.id}", f"Ronda {round_.number} cerrada en «{group.name}»", "round_closed", context, group, round_)
