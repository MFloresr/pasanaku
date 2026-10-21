"""In-app notifications (the bell). Called explicitly from `services.py` and the reminder command.

Why services and not Django signals: a notification needs context a signal does not have (who did the action, which
round a contribution belongs to, who must hear about it), and `post_save` fires for every save, including the bulk
changes of the daily jobs. Calling these functions from the place where the event happens keeps the rules in one
readable spot and leaves the existing business logic untouched.

Every function is safe to call twice: `dedupe_key` plus a unique constraint means the same event never shows twice.
"""

from django.db import IntegrityError, transaction

from .models import Contribution, Group, Notification, Round


def notify(recipient, kind: str, title: str, message: str, key: str, group: Group | None = None, round_: Round | None = None) -> Notification | None:
    """Creates the notification, or returns None if that event was already notified to that person."""
    try:
        with transaction.atomic():
            return Notification.objects.create(recipient=recipient, group=group, round=round_, type=kind, title=title[:120], message=message[:300], dedupe_key=key)
    except IntegrityError:
        return None


def money(group: Group, amount) -> str:
    return f"{amount:.2f} {group.currency}"


def name_of(user) -> str:
    return user.first_name or user.username


def group_started(group: Group, rounds) -> None:
    """The group began: everybody hears it, and each person is told which round they collect."""
    for round_ in rounds:
        user = round_.beneficiary.user
        notify(user, Notification.Type.GROUP_STARTED, "El pasanaku ha empezado", f"{group.name}: el administrador inició el grupo.", f"started:{group.id}", group, round_)
        notify(
            user,
            Notification.Type.TURN_ASSIGNED,
            "Ya tienes turno de cobro",
            f"{group.name}: cobras en la ronda {round_.number}, prevista para el {round_.scheduled_date:%d/%m/%Y}.",
            f"turn:{round_.id}",
            group,
            round_,
        )


def round_closed(round_: Round, next_round: Round | None) -> None:
    group = round_.group
    beneficiary = name_of(round_.beneficiary.user)
    for membership in group.memberships.filter(is_active=True).select_related("user"):
        notify(membership.user, Notification.Type.ROUND_CLOSED, f"Ronda {round_.number} cerrada", f"{group.name}: cobró {beneficiary}.", f"closed:{round_.id}", group, round_)
    if next_round:
        notify(
            next_round.beneficiary.user,
            Notification.Type.TURN_ASSIGNED,
            "Es tu turno de cobro",
            f"{group.name}: ya está en curso la ronda {next_round.number}, en la que cobras.",
            f"turn_now:{next_round.id}",
            group,
            next_round,
        )


def payment_recorded(contribution: Contribution, by_user) -> None:
    """A contribution was marked as paid: whoever collects this round hears it, and so does the payer if someone else recorded it."""
    round_ = contribution.round
    group = round_.group
    payer = contribution.membership.user
    key = f"paid:{contribution.id}"
    beneficiary = round_.beneficiary.user
    if beneficiary.id != payer.id:
        notify(beneficiary, Notification.Type.PAYMENT_RECEIVED, "Aporte registrado", f"{group.name}: {name_of(payer)} ha pagado su aporte de {money(group, contribution.amount)} (ronda {round_.number}).", key, group, round_)
    if payer.id != getattr(by_user, "id", None):
        notify(payer, Notification.Type.PAYMENT_RECEIVED, "Tu aporte está registrado", f"{group.name}: se registró tu aporte de {money(group, contribution.amount)} (ronda {round_.number}).", key, group, round_)


def payment_reminder(contribution: Contribution, kind: str, key: str, title: str, message: str) -> Notification | None:
    """`kind` is Notification.Type.PAYMENT_DUE or PAYMENT_LATE."""
    round_ = contribution.round
    return notify(contribution.membership.user, kind, title, message, key, round_.group, round_)
