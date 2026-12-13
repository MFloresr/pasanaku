"""Data-protection features: export everything we hold about a user, and delete (anonymise) the account."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from pasanaku.exceptions import BusinessRuleError
from pasanaku.models import ActivityLog, Contribution, Group, Membership, PushSubscription

from .models import Profile, SocialAccount, TwoFactor

User = get_user_model()
DELETED_NAME = "Usuario eliminado"


def export_user_data(user) -> dict:
    """Everything linked to the user (GDPR art. 15 and 20), as plain JSON-friendly data."""
    profile = Profile.objects.filter(user=user).first()
    memberships = Membership.objects.filter(user=user).select_related("group")
    contributions = Contribution.objects.filter(membership__user=user).select_related("round__group").order_by("round__group_id", "round__number")
    activity = ActivityLog.objects.filter(user=user).select_related("group").order_by("created_at")
    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
            "created_at": user.date_joined.isoformat(),
            "phone": profile.phone if profile else "",
            "avatar_url": profile.avatar_url if profile else "",
            "language": profile.language if profile else "",
            "privacy_policy_accepted_at": profile.privacy_accepted_at.isoformat() if profile and profile.privacy_accepted_at else None,
        },
        "two_factor_enabled_at": next((t.confirmed_at.isoformat() for t in TwoFactor.objects.filter(user=user, confirmed_at__isnull=False)), None),
        "social_accounts": [{"provider": s.provider, "linked_at": s.created_at.isoformat()} for s in SocialAccount.objects.filter(user=user)],
        "push_devices": [{"device": s.user_agent, "enabled_at": s.created_at.isoformat()} for s in PushSubscription.objects.filter(user=user)],
        "groups_administered": [{"id": g.id, "name": g.name, "status": g.status} for g in Group.objects.filter(admin=user)],
        "memberships": [
            {"group": m.group.name, "group_id": m.group_id, "turn": m.order, "joined_at": m.joined_at.isoformat(), "active": m.is_active}
            for m in memberships
        ],
        "contributions": [
            {
                "group": c.round.group.name,
                "round": c.round.number,
                "amount": str(c.amount),
                "currency": c.round.group.currency,
                "status": c.status,
                "late_fee": str(c.late_fee),
                "late_fee_status": c.fee_status,
                "paid_at": c.paid_at.isoformat() if c.paid_at else None,
            }
            for c in contributions
        ],
        "activity": [{"group": a.group.name, "action": a.action, "detail": a.detail, "at": a.created_at.isoformat()} for a in activity],
    }


@transaction.atomic
def delete_account(user, password: str) -> None:
    """Anonymise the account (GDPR art. 17).

    Rounds and contributions belong to other people's groups too, so the rows stay, tied to an anonymous
    «Usuario eliminado». It cannot be done while the user would leave a pasanaku half-way.
    """
    if not user.has_usable_password():
        raise BusinessRuleError("Antes de borrar la cuenta, crea una contraseña.", status_code=400, code="password_required")
    if not user.check_password(password or ""):
        raise BusinessRuleError("La contraseña no es correcta.", status_code=400, code="wrong_password")

    blocking = Group.objects.filter(admin=user, status__in=[Group.Status.DRAFT, Group.Status.ACTIVE]) | Group.objects.filter(
        memberships__user=user, memberships__is_active=True, status=Group.Status.ACTIVE
    )
    names = sorted({g.name for g in blocking.distinct()})
    if names:
        raise BusinessRuleError(
            "No puedes borrar la cuenta mientras participes en pasanakus sin terminar: " + ", ".join(names)
            + ". Cancela los que administras sin iniciar y espera a que termine el resto.",
            status_code=409,
            code="active_groups",
        )

    # Still in draft groups as a plain member: leave them
    Membership.objects.filter(user=user, group__status=Group.Status.DRAFT, is_active=True).update(is_active=False, order=None)

    PushSubscription.objects.filter(user=user).delete()  # the phones stop receiving reminders
    SocialAccount.objects.filter(user=user).delete()
    TwoFactor.objects.filter(user=user).delete()
    Profile.objects.filter(user=user).update(phone="", avatar_url="", privacy_accepted_at=None, email_verified_at=None)
    user.username = f"deleted-{user.pk}"
    user.email = ""
    user.first_name = DELETED_NAME
    user.is_active = False
    user.set_unusable_password()
    user.save()


# --- Password recovery ------------------------------------------------------------------------
# No table of its own: the token is signed with the user's current password hash and last login, so it
# stops working as soon as the password changes, and it expires by itself (PASSWORD_RESET_TIMEOUT).

import logging  # noqa: E402

from django.conf import settings  # noqa: E402
from django.contrib.auth.password_validation import validate_password  # noqa: E402
from django.contrib.auth.tokens import default_token_generator  # noqa: E402
from django.core.exceptions import ValidationError as DjangoValidationError  # noqa: E402
from django.core.mail import EmailMultiAlternatives  # noqa: E402
from django.template.loader import render_to_string  # noqa: E402
from django.utils.encoding import force_bytes, force_str  # noqa: E402
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode  # noqa: E402

logger = logging.getLogger(__name__)


def send_password_reset(email: str) -> None:
    """Sends the recovery link if the address belongs to an account. The caller answers the same either way."""
    if not settings.DEBUG and settings.EMAIL_BACKEND.endswith("console.EmailBackend"):
        logger.warning("Recuperación de contraseña pedida, pero el servidor no tiene correo configurado.")
        return
    for user in User.objects.filter(email__iexact=email.strip(), is_active=True):
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?uid={uid}&token={default_token_generator.make_token(user)}"
        context = {"name": user.first_name or user.username, "link": link, "minutes": settings.PASSWORD_RESET_TIMEOUT // 60}
        try:
            message = EmailMultiAlternatives(
                subject="Restablece tu contraseña de Pasanaku",
                body=render_to_string("pasanaku/email/password_reset.txt", context),
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[user.email],
            )
            message.attach_alternative(render_to_string("pasanaku/email/password_reset.html", context), "text/html")
            message.send()
        except Exception:  # SMTP down: the answer must not reveal whether the account exists
            logger.exception("No se pudo enviar el correo de recuperación al usuario %s", user.pk)


def reset_password(uid: str, token: str, password: str) -> None:
    invalid = BusinessRuleError("El enlace no es válido o ha caducado. Pide uno nuevo.", status_code=400, code="invalid_reset_link")
    try:
        user = User.objects.get(pk=force_str(urlsafe_base64_decode(uid)), is_active=True)
    except (User.DoesNotExist, ValueError, TypeError, OverflowError):
        raise invalid from None
    if not default_token_generator.check_token(user, token):
        raise invalid
    try:
        validate_password(password, user)
    except DjangoValidationError as error:
        raise BusinessRuleError(" ".join(error.messages), status_code=400, code="weak_password") from None
    user.set_password(password)
    user.save(update_fields=["password"])
    # The link arrived by e-mail, so the address is theirs
    Profile.objects.update_or_create(user=user, defaults={"email_verified_at": timezone.now()})
