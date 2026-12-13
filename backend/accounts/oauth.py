"""Sign in with Google or GitHub.

The browser only brings a proof (Google's ID token or GitHub's one-use code). The server checks it with the
provider, takes the address the provider has verified and opens, links or creates the account.
"""

import logging
import re
import secrets
from dataclasses import dataclass

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from google.auth import exceptions as google_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from pasanaku.exceptions import BusinessRuleError
from pasanaku.models import PushSubscription

from . import two_factor
from .models import Profile, SocialAccount

User = get_user_model()
logger = logging.getLogger(__name__)

GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_API = "https://api.github.com"
TIMEOUT = 10


@dataclass(frozen=True)
class Identity:
    provider: str
    uid: str
    email: str  # verified by the provider
    name: str


def _not_configured():
    return BusinessRuleError("Esta forma de entrar no está disponible.", status_code=503, code="oauth_not_configured")


def _rejected():
    return BusinessRuleError("No se ha podido comprobar tu identidad. Inténtalo de nuevo.", code="oauth_rejected")


def _unreachable():
    return BusinessRuleError("No se ha podido contactar con el proveedor. Inténtalo en un momento.", status_code=502, code="oauth_unreachable")


def _unverified():
    return BusinessRuleError("Tu cuenta no tiene un correo verificado. Verifícalo en el proveedor y vuelve a intentarlo.", code="email_not_verified")


def google_identity(token: str) -> Identity:
    if not settings.GOOGLE_CLIENT_ID:
        raise _not_configured()
    try:
        # Checks signature, expiry, issuer and that the token was issued for this application
        claims = id_token.verify_oauth2_token(token, google_requests.Request(), settings.GOOGLE_CLIENT_ID, clock_skew_in_seconds=10)
    except google_exceptions.TransportError:
        raise _unreachable() from None
    except (ValueError, google_exceptions.GoogleAuthError):
        raise _rejected() from None
    if claims.get("email_verified") is not True or not claims.get("email"):
        raise _unverified()
    return Identity(SocialAccount.Provider.GOOGLE, str(claims["sub"]), claims["email"], claims.get("given_name") or claims.get("name") or "")


def github_identity(code: str, redirect_uri: str) -> Identity:
    if not (settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET):
        raise _not_configured()
    if redirect_uri != f"{settings.FRONTEND_URL.rstrip('/')}/auth/github/callback":
        raise _rejected()
    try:
        answer = requests.post(
            GITHUB_TOKEN_URL,
            data={"client_id": settings.GITHUB_CLIENT_ID, "client_secret": settings.GITHUB_CLIENT_SECRET, "code": code, "redirect_uri": redirect_uri},
            headers={"Accept": "application/json"},
            timeout=TIMEOUT,
        )
        answer.raise_for_status()
        access_token = answer.json().get("access_token")  # a bad code answers 200 with an `error` field
        if not access_token:
            raise _rejected()
        headers = {"Authorization": f"Bearer {access_token}", "Accept": "application/vnd.github+json"}
        profile = requests.get(f"{GITHUB_API}/user", headers=headers, timeout=TIMEOUT)
        emails = requests.get(f"{GITHUB_API}/user/emails", headers=headers, timeout=TIMEOUT)
        profile.raise_for_status()
        emails.raise_for_status()
        profile, emails = profile.json(), emails.json()
    except (requests.RequestException, ValueError):
        logger.warning("GitHub no respondió como se esperaba", exc_info=True)
        raise _unreachable() from None
    email = next((e["email"] for e in emails if e.get("primary") is True and e.get("verified") is True), None)
    if not email:
        raise _unverified()
    return Identity(SocialAccount.Provider.GITHUB, str(profile["id"]), email, profile.get("name") or profile.get("login") or "")


def _free_username(email: str) -> str:
    base = re.sub(r"[^\w.+-]", "", email.split("@")[0])[:140] or "usuario"
    username = base
    while User.objects.filter(username__iexact=username).exists():
        username = f"{base}-{secrets.token_hex(3)}"
    return username


def _claim_account(user) -> bool:
    """First proof that the address is theirs, on an account made with a password. Returns whether it was removed.

    Registering does not check the address, so whoever chose that password may be someone else: it stops working,
    and so do the sessions and the phones already connected.
    """
    profile, _ = Profile.objects.get_or_create(user=user)
    if profile.email_verified_at:
        return False
    now = timezone.now()
    profile.email_verified_at = now
    removed = user.has_usable_password()
    if removed:
        user.set_unusable_password()
        user.save(update_fields=["password"])
        profile.sessions_valid_from = now
        PushSubscription.objects.filter(user=user).delete()
    profile.save(update_fields=["email_verified_at", "sessions_valid_from"])
    return removed


@transaction.atomic
def resolve_user(identity: Identity):
    """The account this identity opens: the linked one, else the one with that address, else a new one.

    Returns (user, password_removed, link_after_code). An account with a second factor is not touched when found
    by address: the link is made after the code, so controlling the e-mail is not enough to get in.
    """
    link = SocialAccount.objects.select_related("user").filter(provider=identity.provider, provider_uid=identity.uid).first()
    removed, pending = False, None
    if link:
        user = link.user
    else:
        matches = list(User.objects.filter(email__iexact=identity.email)[:2])
        if len(matches) > 1:
            raise BusinessRuleError("Hay varias cuentas con ese correo. Entra con tu usuario y contraseña.", status_code=409, code="ambiguous_email")
        if matches:
            user = matches[0]
            if user.is_staff or user.is_superuser:
                raise BusinessRuleError("Las cuentas de administración entran con contraseña.", status_code=403, code="staff_account")
        else:
            user = User(username=_free_username(identity.email), email=identity.email.lower(), first_name=identity.name[:60])
            user.set_unusable_password()
            user.save()
            now = timezone.now()
            Profile.objects.create(user=user, privacy_accepted_at=now, email_verified_at=now)
    if not user.is_active:
        raise BusinessRuleError("Esta cuenta está desactivada.", status_code=403, code="inactive_account")
    if not link:
        if two_factor.is_enabled(user):
            pending = [str(identity.provider), identity.uid]
        else:
            removed = _claim_account(user)
            SocialAccount.objects.create(user=user, provider=identity.provider, provider_uid=identity.uid)
    return user, removed, pending
