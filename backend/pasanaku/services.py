"""Business rules of the Pasanaku. Views only validate input and call these functions."""

import calendar
import random
import secrets
from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone

from .exceptions import BusinessRuleError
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
    return group


# --- Rounds and contributions ----------------------------------------------------------------


@transaction.atomic
def close_round(round_: Round, user) -> Round:
    group = lock_group(round_.group_id)
    require_admin(group, user)
    round_ = Round.objects.select_for_update().get(pk=round_.pk)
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
    return round_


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
    contribution.save(update_fields=["status", "paid_at", "recorded_by"])
    log(group, user, "contribution_updated", f"{contribution.membership.user.get_username()} · ronda {contribution.round.number} · {new_status}")
    return contribution


def mark_late_contributions(today: date | None = None) -> int:
    """Pending contributions whose round date already passed become `retrasado`. Never closes a round."""
    today = today or timezone.localdate()
    return Contribution.objects.filter(
        status=Contribution.Status.PENDING,
        round__scheduled_date__lt=today,
        round__group__status=Group.Status.ACTIVE,
    ).exclude(round__status=Round.Status.CLOSED).update(status=Contribution.Status.LATE)
