"""Business rules of the Pasanaku. Views only validate input and call these functions."""

import calendar
import random
import secrets
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.utils import timezone

from .exceptions import BusinessRuleError
from . import emails, inbox
from .models import ActivityLog, Contribution, Group, Membership, Round

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I to avoid typos when sharing the code
CODE_LENGTH = 8
MIN_PARTICIPANTS = 2


def forbidden(message: str) -> BusinessRuleError:
    return BusinessRuleError(message, status_code=403, code="forbidden")


def log(group: Group, user, action: str, detail: str = "") -> None:
    ActivityLog.objects.create(group=group, user=user, action=action, detail=detail[:300])


def generate_invite_code() -> str:
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
        if not Group.objects.filter(invite_code=code).exists():
            return code


def active_members(group: Group):
    return group.memberships.filter(is_active=True).select_related("user")


def lock_group(group_id: int) -> Group:
    return Group.objects.select_for_update().get(pk=group_id)


def require_admin(group: Group, user) -> None:
    if group.admin_id != user.id:
        raise forbidden("Solo el administrador del grupo puede hacer esto.")


def require_status(group: Group, *allowed: str, message: str) -> None:
    if group.status not in allowed:
        raise BusinessRuleError(message, status_code=409, code="invalid_state")


# --- Group lifecycle -------------------------------------------------------------------------


@transaction.atomic
def create_group(admin, data: dict) -> Group:
    group = Group.objects.create(admin=admin, invite_code=generate_invite_code(), **data)
    Membership.objects.create(user=admin, group=group)
    log(group, admin, "group_created", group.name)
    return group


@transaction.atomic
def regenerate_invite_code(group: Group, user) -> Group:
    group = lock_group(group.pk)
    require_admin(group, user)
    require_status(group, Group.Status.DRAFT, message="El código solo se puede cambiar antes de iniciar el pasanaku.")
    group.invite_code = generate_invite_code()
    group.save(update_fields=["invite_code"])
    log(group, user, "invite_code_generated")
    return group


@transaction.atomic
def join_group(user, code: str) -> Group:
    code = (code or "").strip().upper()
    group = Group.objects.select_for_update().filter(invite_code=code).first()
    if group is None:
        raise BusinessRuleError("El código de invitación no existe.", status_code=404, code="invalid_code")
    require_status(group, Group.Status.DRAFT, message="Este pasanaku ya no admite nuevos participantes.")
    membership = Membership.objects.filter(user=user, group=group).first()
    if membership and membership.is_active:
        raise BusinessRuleError("Ya participas en este grupo.", code="already_member")
    if active_members(group).count() >= group.max_participants:
        raise BusinessRuleError("El grupo ya está completo.", code="group_full")
    if membership:  # someone who left the draft group rejoins
        membership.is_active = True
        membership.order = None
        membership.save(update_fields=["is_active", "order"])
    else:
        Membership.objects.create(user=user, group=group)
    log(group, user, "member_joined", user.get_username())
    return group


@transaction.atomic
def leave_group(group: Group, user) -> None:
    group = lock_group(group.pk)
    if group.admin_id == user.id:
        raise BusinessRuleError("El administrador no puede abandonar el grupo; puede cancelarlo antes de iniciarlo.")
    if group.status != Group.Status.DRAFT:
        raise BusinessRuleError("No se puede abandonar un pasanaku después de que haya comenzado.", status_code=409, code="invalid_state")
    membership = Membership.objects.filter(group=group, user=user, is_active=True).first()
    if membership is None:
        raise BusinessRuleError("No participas en este grupo.", status_code=404, code="not_member")
    membership.is_active = False
    membership.order = None
    membership.save(update_fields=["is_active", "order"])
    log(group, user, "member_left", user.get_username())


@transaction.atomic
def remove_member(group: Group, user, membership_id: int) -> Group:
    """The admin takes a participant out of a group that has not started yet."""
    group = lock_group(group.pk)
    require_admin(group, user)
    require_status(group, Group.Status.DRAFT, message="No se puede quitar a nadie después de iniciar el pasanaku.")
    membership = Membership.objects.select_related("user").filter(pk=membership_id, group=group, is_active=True).first()
    if membership is None:
        raise BusinessRuleError("Ese participante no está en el grupo.", status_code=404, code="not_member")
    if membership.user_id == group.admin_id:
        raise BusinessRuleError("El administrador no puede quitarse a sí mismo; puede cancelar el grupo.", code="cannot_remove_admin")
    membership.is_active = False
    membership.order = None
    membership.save(update_fields=["is_active", "order"])
    # The saved turn order had a gap now: close it so the remaining people keep the order the admin chose
    remaining = sorted(active_members(group), key=lambda m: (m.order is None, m.order))
    if remaining and all(m.order is not None for m in remaining):
        for position, member in enumerate(remaining, start=1):
            if member.order != position:
                Membership.objects.filter(pk=member.pk).update(order=position)
    log(group, user, "member_removed", membership.user.get_username())
    return group


@transaction.atomic
def cancel_group(group: Group, user) -> Group:
    group = lock_group(group.pk)
    require_admin(group, user)
    require_status(group, Group.Status.DRAFT, message="Solo se puede cancelar un pasanaku antes de iniciarlo.")
    group.status = Group.Status.CANCELLED
    group.save(update_fields=["status"])
    log(group, user, "group_cancelled")
    return group


@transaction.atomic
def set_order(group: Group, user, membership_ids: list[int]) -> Group:
    group = lock_group(group.pk)
    require_admin(group, user)
    require_status(group, Group.Status.DRAFT, message="El orden solo se puede cambiar antes de iniciar el pasanaku.")
    members = {m.pk: m for m in active_members(group)}
    if sorted(membership_ids) != sorted(members):
        raise BusinessRuleError("El orden debe incluir exactamente a todos los participantes, una sola vez.", code="invalid_order")
    for position, membership_id in enumerate(membership_ids, start=1):
        Membership.objects.filter(pk=membership_id).update(order=position)
    log(group, user, "order_changed")
    return group


def add_period(start: date, frequency: str, steps: int) -> date:
    if frequency == Group.Frequency.WEEKLY:
        return start + timedelta(weeks=steps)
    if frequency == Group.Frequency.BIWEEKLY:
        return start + timedelta(weeks=2 * steps)
    month_index = start.month - 1 + steps
    year, month = start.year + month_index // 12, month_index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


@transaction.atomic
def start_group(group: Group, user, order_mode: str = "random") -> Group:
    group = lock_group(group.pk)
    require_admin(group, user)
    require_status(group, Group.Status.DRAFT, message="Este pasanaku ya se inició o está cancelado.")
    members = list(active_members(group))
    if len(members) < MIN_PARTICIPANTS:
        raise BusinessRuleError(f"Hacen falta al menos {MIN_PARTICIPANTS} participantes para iniciar el pasanaku.", code="not_enough_members")

    if order_mode == "manual":
        orders = sorted(m.order for m in members if m.order is not None)
        if orders != list(range(1, len(members) + 1)):
            raise BusinessRuleError("Define primero el orden de cobro de todos los participantes.", code="order_not_set")
        members.sort(key=lambda m: m.order)
    else:
        random.shuffle(members)
        for position, member in enumerate(members, start=1):
            member.order = position
            member.save(update_fields=["order"])

    for number, member in enumerate(members, start=1):
        round_ = Round.objects.create(
            group=group,
            number=number,
            beneficiary=member,
            scheduled_date=add_period(group.start_date, group.frequency, number - 1),
            status=Round.Status.IN_PROGRESS if number == 1 else Round.Status.PENDING,
        )
        Contribution.objects.bulk_create([Contribution(round=round_, membership=payer, amount=group.amount) for payer in members])
    group.status = Group.Status.ACTIVE
    group.save(update_fields=["status"])
    log(group, user, "group_started", f"{len(members)} participantes, orden {'manual' if order_mode == 'manual' else 'aleatorio'}")
    inbox.group_started(group, group.rounds.select_related("beneficiary__user"))
    return group


# --- Rounds and contributions ----------------------------------------------------------------


@transaction.atomic
def close_round(round_: Round, user) -> Round:
    group = lock_group(round_.group_id)
    round_ = Round.objects.select_for_update().select_related("beneficiary").get(pk=round_.pk)
    # The admin closes any round; whoever collects it can close their own with "Cobrado"
    if group.admin_id != user.id and round_.beneficiary.user_id != user.id:
        raise forbidden("Solo el administrador o quien cobra la ronda puede cerrarla.")
    if group.status != Group.Status.ACTIVE:
        raise BusinessRuleError("El pasanaku no está activo.", status_code=409, code="invalid_state")
    if round_.status != Round.Status.IN_PROGRESS:
        raise BusinessRuleError("Solo se puede cerrar la ronda en curso; no se puede saltar rondas.", status_code=409, code="invalid_state")
    open_count = round_.contributions.exclude(status=Contribution.Status.PAID).count()
    if open_count:
        raise BusinessRuleError(f"No se puede cerrar la ronda: faltan {open_count} aportes por pagar.", status_code=409, code="open_contributions")

    round_.status = Round.Status.CLOSED
    round_.closed_at = timezone.now()
    round_.collector = round_.beneficiary
    round_.save(update_fields=["status", "closed_at", "collector"])
    log(group, user, "round_closed", f"Ronda {round_.number}: cobra {round_.beneficiary.user.get_username()}")

    next_round = group.rounds.filter(number=round_.number + 1).first()
    if next_round:
        next_round.status = Round.Status.IN_PROGRESS
        next_round.save(update_fields=["status"])
    else:
        group.status = Group.Status.FINISHED
        group.save(update_fields=["status"])
        log(group, user, "group_finished")
    inbox.round_closed(round_, next_round)
    transaction.on_commit(lambda: emails.round_closed_notice(round_))  # after the commit, so a slow mail server never holds the transaction
    return round_


# --- Late fees ---------------------------------------------------------------------------------

CENT = Decimal("0.01")


def calculate_late_fee(group: Group, base_amount: Decimal, due_date: date, until: date) -> Decimal:
    """Fee for a contribution due on `due_date` and still unpaid (or paid) on `until`, with the group's own rules.

    The grace days come first: with 2 days of grace, paying 2 days late costs nothing; the 3rd day is day 1 of delay.
    """
    if group.late_fee_mode == Group.LateFeeMode.NONE or group.late_fee_value <= 0:
        return Decimal("0.00")
    days_late = (until - due_date).days - group.late_fee_grace_days
    if days_late <= 0:
        return Decimal("0.00")
    if group.late_fee_mode == Group.LateFeeMode.FIXED:
        fee = group.late_fee_value
    elif group.late_fee_mode == Group.LateFeeMode.PERCENT:
        fee = base_amount * group.late_fee_value / 100
    else:  # per day
        fee = group.late_fee_value * days_late
    if group.late_fee_cap is not None:
        fee = min(fee, group.late_fee_cap)
    return fee.quantize(CENT, rounding=ROUND_HALF_UP)


def assess_fee(contribution: Contribution, until: date) -> None:
    """Recomputes the fee of a contribution as of `until` (does not save). Fees already collected or waived are final."""
    if contribution.fee_status in (Contribution.FeeStatus.COLLECTED, Contribution.FeeStatus.WAIVED):
        return
    round_ = contribution.round
    fee = calculate_late_fee(round_.group, contribution.amount, round_.scheduled_date, until)
    contribution.late_fee = fee
    contribution.fee_status = Contribution.FeeStatus.PENDING if fee > 0 else Contribution.FeeStatus.NONE


def assess_late_fees(today: date | None = None) -> int:
    """Daily job: updates the fee of every overdue, unpaid contribution (it grows day by day in «por día» groups)."""
    today = today or timezone.localdate()
    overdue = (
        Contribution.objects.filter(round__group__status=Group.Status.ACTIVE, round__scheduled_date__lt=today)
        .exclude(status=Contribution.Status.PAID)
        .exclude(round__status=Round.Status.CLOSED)
        .exclude(round__group__late_fee_mode=Group.LateFeeMode.NONE)
        .select_related("round__group")
    )
    changed = 0
    for contribution in overdue:
        before = (contribution.late_fee, contribution.fee_status)
        assess_fee(contribution, today)
        if (contribution.late_fee, contribution.fee_status) != before:
            contribution.save(update_fields=["late_fee", "fee_status"])
            changed += 1
    return changed


@transaction.atomic
def set_fee_status(contribution: Contribution, user, new_status: str) -> Contribution:
    """The admin marks a fee as collected, waives it, or puts it back as pending. The app never moves the money."""
    contribution = Contribution.objects.select_related("round__group", "membership__user").select_for_update().get(pk=contribution.pk)
    group = contribution.round.group
    require_admin(group, user)
    if group.status not in (Group.Status.ACTIVE, Group.Status.FINISHED):
        raise BusinessRuleError("El grupo no está en marcha.", status_code=409, code="invalid_state")
    if contribution.late_fee <= 0 and contribution.fee_status == Contribution.FeeStatus.NONE:
        raise BusinessRuleError("Este aporte no tiene multa.", status_code=409, code="no_fee")
    if new_status == Contribution.FeeStatus.NONE:
        raise BusinessRuleError("Una multa no se puede borrar: perdónala.", code="invalid_fee_status")
    contribution.fee_status = new_status
    contribution.save(update_fields=["fee_status"])
    log(group, user, "fee_updated", f"{contribution.membership.user.get_username()} · ronda {contribution.round.number} · {new_status}")
    return contribution


@transaction.atomic
def update_contribution(contribution: Contribution, user, new_status: str) -> Contribution:
    contribution = Contribution.objects.select_related("round", "membership__user").select_for_update().get(pk=contribution.pk)
    group = contribution.round.group
    is_admin = group.admin_id == user.id
    if not is_admin:
        if contribution.membership.user_id != user.id:
            raise forbidden("Solo puedes modificar tu propio aporte.")
        if not group.allows_self_payment:
            raise forbidden("El administrador no permite que cada participante registre su aporte.")
        if new_status == Contribution.Status.LATE:
            raise forbidden("Solo el administrador puede marcar un aporte como retrasado.")
    if group.status != Group.Status.ACTIVE:
        raise BusinessRuleError("El pasanaku no está activo.", status_code=409, code="invalid_state")
    if contribution.round.status == Round.Status.CLOSED:
        raise BusinessRuleError("La ronda ya está cerrada: no se pueden cambiar sus aportes.", status_code=409, code="invalid_state")
    if contribution.round.status == Round.Status.PENDING and not is_admin:
        raise BusinessRuleError("Esta ronda todavía no ha empezado.", status_code=409, code="invalid_state")

    contribution.status = new_status
    if new_status == Contribution.Status.PAID:
        contribution.paid_at = timezone.now()
        contribution.recorded_by = user
    else:
        contribution.paid_at = None
        contribution.recorded_by = user
    # Paying freezes the fee as of the payment day; going back to pending recomputes it as of today
    assess_fee(contribution, timezone.localdate(contribution.paid_at) if new_status == Contribution.Status.PAID else timezone.localdate())
    contribution.save(update_fields=["status", "paid_at", "recorded_by", "late_fee", "fee_status"])
    log(group, user, "contribution_updated", f"{contribution.membership.user.get_username()} · ronda {contribution.round.number} · {new_status}")
    if new_status == Contribution.Status.PAID:
        inbox.payment_recorded(contribution, user)
    return contribution


def mark_late_contributions(today: date | None = None) -> int:
    """Pending contributions whose round date already passed become `retrasado`. Never closes a round."""
    today = today or timezone.localdate()
    updated = Contribution.objects.filter(
        status=Contribution.Status.PENDING,
        round__scheduled_date__lt=today,
        round__group__status=Group.Status.ACTIVE,
    ).exclude(round__status=Round.Status.CLOSED).update(status=Contribution.Status.LATE)
    assess_late_fees(today)
    return updated
