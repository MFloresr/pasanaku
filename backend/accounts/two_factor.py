"""Second factor: codes from an authenticator app (TOTP, RFC 6238) and one-use recovery codes.

With it enabled, the password (or Google, or GitHub) only earns a short-lived signed `temp_token`, and the
session is handed out when a code is added to it. The shared secret is stored encrypted and the recovery
codes only as hashes. Too many wrong codes lock the second factor for a while, whoever is trying.
"""

import base64
import hashlib
import re
import secrets
import time
from datetime import timedelta

import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from rest_framework_simplejwt.tokens import RefreshToken

from pasanaku.exceptions import BusinessRuleError

from .models import Profile, SocialAccount, TwoFactor

User = get_user_model()

ISSUER = "Pasanaku"
SALT = "pasanaku.two-factor"
CHALLENGE_SECONDS = 300
MAX_FAILURES = 5
LOCK = timedelta(minutes=15)
RECOVERY_CODES = 10
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/i/l


def _now() -> float:
    return time.time()


def _fernet() -> Fernet:
    # Derived from SECRET_KEY: changing it invalidates the apps already set up (recovery codes keep working)
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"totp:{settings.SECRET_KEY}".encode()).digest()))


def is_enabled(user) -> bool:
    return TwoFactor.objects.filter(user=user, confirmed_at__isnull=False).exists()


def status(user) -> dict:
    row = TwoFactor.objects.filter(user=user, confirmed_at__isnull=False).first()
    return {"enabled": row is not None, "recovery_codes_left": len(row.recovery_codes) if row else 0}


# --- Signing in -------------------------------------------------------------------------------------
def tokens_for(user) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def _fingerprint(user) -> str:
    """Changes when the password does or the sessions are closed, which cancels the pending challenges."""
    valid_from = Profile.objects.filter(user=user).values_list("sessions_valid_from", flat=True).first()
    return salted_hmac(SALT, f"{user.password}|{valid_from}").hexdigest()[:20]


def session_for(user, link: list | None = None) -> dict:
    """What a correct first factor gets: the session, or the challenge asking for the code.

    `link` is a [provider, id] still to be attached to the account once the code proves who is asking.
    """
    if not is_enabled(user):
        return tokens_for(user)
    return {"requires_2fa": True, "temp_token": signing.dumps({"u": user.pk, "f": _fingerprint(user), "l": link}, salt=SALT)}


def complete_sign_in(temp_token: str, code: str) -> dict:
    expired = BusinessRuleError("Ha pasado demasiado tiempo. Vuelve a entrar.", code="expired_challenge")
    try:
        data = signing.loads(temp_token, salt=SALT, max_age=CHALLENGE_SECONDS)
    except signing.BadSignature:
        raise expired from None
    user = User.objects.filter(pk=data["u"], is_active=True).first()
    if not user or not constant_time_compare(data["f"], _fingerprint(user)):
        raise expired
    check_code(user, code)
    if data["l"]:
        provider, uid = data["l"]
        SocialAccount.objects.get_or_create(provider=provider, provider_uid=uid, defaults={"user": user})
        Profile.objects.update_or_create(user=user, defaults={"email_verified_at": timezone.now()})
    return tokens_for(user)


# --- Codes ------------------------------------------------------------------------------------------
def _hash(recovery_code: str) -> str:
    return hashlib.sha256(re.sub(r"[\s-]", "", recovery_code).lower().encode()).hexdigest()


def _use_app_code(row: TwoFactor, code: str) -> bool:
    code = code.replace(" ", "")
    if len(code) != 6 or not code.isdigit():
        return False
    try:
        totp = pyotp.TOTP(_fernet().decrypt(row.secret.encode()).decode())
        step = totp.verify_and_get_timecode(code, for_time=_now(), valid_window=1)  # tolerates a clock 30 s off
    except (InvalidToken, pyotp.OTPVerificationError):
        return False
    if row.last_used_step is not None and step <= row.last_used_step:
        return False  # a code works once
    row.last_used_step = step
    return True


def _use_recovery_code(row: TwoFactor, code: str) -> bool:
    digest = _hash(code)
    if digest not in row.recovery_codes:
        return False
    row.recovery_codes = [h for h in row.recovery_codes if h != digest]
    return True


def check_code(user, code: str, *, recovery: bool = True, confirmed: bool = True) -> None:
    """Uses the code up, or raises. The count of failures is saved before raising."""
    with transaction.atomic():
        row = TwoFactor.objects.select_for_update().filter(user=user, confirmed_at__isnull=not confirmed).first()
        if row is None:
            raise BusinessRuleError("La verificación en dos pasos no está preparada en esta cuenta.", code="two_factor_off")
        locked = row.locked_until is not None and row.locked_until > timezone.now()
        correct = False
        if not locked:
            correct = _use_app_code(row, code) or (recovery and _use_recovery_code(row, code))
            row.failed_attempts = 0 if correct else row.failed_attempts + 1
            row.locked_until = None
            if row.failed_attempts >= MAX_FAILURES:
                row.failed_attempts, row.locked_until = 0, timezone.now() + LOCK
                locked = True
            row.save()
    if locked:
        raise BusinessRuleError("Demasiados códigos incorrectos. Espera 15 minutos.", status_code=429, code="two_factor_locked")
    if not correct:
        raise BusinessRuleError("El código no es correcto.", code="invalid_code")


# --- Turning it on and off --------------------------------------------------------------------------
def _new_recovery_codes(row: TwoFactor) -> list[str]:
    codes = ["-".join("".join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3)) for _ in range(RECOVERY_CODES)]
    row.recovery_codes = [_hash(c) for c in codes]
    return codes


def start_setup(user, password: str) -> dict:
    """A new secret, not active until a first code shows the app has it. Needs the password."""
    if not user.has_usable_password():
        raise BusinessRuleError("Antes de activarla, crea una contraseña.", code="password_required")
    if not user.check_password(password):
        raise BusinessRuleError("La contraseña no es correcta.", code="wrong_password")
    if is_enabled(user):
        raise BusinessRuleError("La verificación en dos pasos ya está activada.", status_code=409, code="two_factor_on")
    secret = pyotp.random_base32()
    TwoFactor.objects.update_or_create(user=user, defaults={"secret": _fernet().encrypt(secret.encode()).decode(), "last_used_step": None})
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email or user.username, issuer_name=ISSUER)
    return {"secret": secret, "qr": segno.make(uri, error="m").svg_data_uri(scale=5, border=2, dark="#000", light="#fff")}


def enable(user, code: str) -> dict:
    """Activates it and closes the other sessions, so none stays open without the second factor."""
    check_code(user, code, recovery=False, confirmed=False)
    row = TwoFactor.objects.get(user=user)
    row.confirmed_at = timezone.now()
    codes = _new_recovery_codes(row)
    row.save()
    Profile.objects.update_or_create(user=user, defaults={"sessions_valid_from": row.confirmed_at})
    return {"recovery_codes": codes, **tokens_for(user)}


def disable(user, code: str) -> None:
    check_code(user, code)
    TwoFactor.objects.filter(user=user).delete()


def renew_recovery_codes(user, code: str) -> list[str]:
    check_code(user, code)
    row = TwoFactor.objects.get(user=user)
    codes = _new_recovery_codes(row)
    row.save(update_fields=["recovery_codes"])
    return codes
