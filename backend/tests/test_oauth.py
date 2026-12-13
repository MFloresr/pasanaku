"""Sign in with Google and GitHub. The providers are replaced: no test leaves the machine."""

import pytest
import requests
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken

from accounts import oauth
from accounts.models import Profile, SocialAccount
from pasanaku.models import PushSubscription

from .conftest import PASSWORD, make_user

User = get_user_model()
GOOGLE = "/api/v1/auth/oauth/google/"
GITHUB = "/api/v1/auth/oauth/github/"
CALLBACK = "http://localhost:5173/auth/github/callback"


@pytest.fixture(autouse=True)
def configured(settings):
    settings.GOOGLE_CLIENT_ID = "google-test-id"
    settings.GITHUB_CLIENT_ID = "github-test-id"
    settings.GITHUB_CLIENT_SECRET = "github-test-secret"
    settings.FRONTEND_URL = "http://localhost:5173"


@pytest.fixture
def google(monkeypatch):
    """What Google would say about the token. Change the dict to change the answer."""
    claims = {"sub": "g-1", "email": "carla@example.com", "email_verified": True, "given_name": "Carla"}
    asked = []

    def verify(token, request, audience, **kwargs):
        asked.append(audience)
        if token != "good":
            raise ValueError("bad token")
        return dict(claims)

    monkeypatch.setattr(oauth.id_token, "verify_oauth2_token", verify)
    claims["asked"] = asked
    return claims


class Answer:
    def __init__(self, data, status=200):
        self.data, self.status = data, status

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(str(self.status))


@pytest.fixture
def github(monkeypatch):
    fake = {
        "token": {"access_token": "gho_test"},
        "/user": {"id": 77, "login": "carlita", "name": None},
        "/user/emails": [
            {"email": "otra@example.com", "primary": False, "verified": True},
            {"email": "carla@example.com", "primary": True, "verified": True},
        ],
    }
    monkeypatch.setattr(oauth.requests, "post", lambda url, **kw: Answer(fake["token"]))
    monkeypatch.setattr(oauth.requests, "get", lambda url, **kw: Answer(fake[url.removeprefix(oauth.GITHUB_API)]))
    return fake


def sign_in(client, token="good"):
    return client.post(GOOGLE, {"id_token": token}, format="json")


def with_github(client, redirect_uri=CALLBACK):
    return client.post(GITHUB, {"code": "one-use", "redirect_uri": redirect_uri}, format="json")


def me(client, access):
    return client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {access}")


def test_google_creates_an_account_without_password(anon, google):
    body = sign_in(anon).json()
    user = User.objects.get()
    assert (user.email, user.first_name, user.username) == ("carla@example.com", "Carla", "carla")
    assert not user.has_usable_password()
    assert google["asked"] == ["google-test-id"]
    assert body["password_removed"] is False
    assert me(anon, body["access"]).json()["has_password"] is False
    assert Profile.objects.get(user=user).privacy_accepted_at


def test_google_signs_in_the_same_account_again(anon, google):
    sign_in(anon)
    google["email"] = "nuevo@example.com"  # the link is by the provider's id, not by the address
    assert sign_in(anon).status_code == 200
    assert User.objects.count() == 1 and SocialAccount.objects.count() == 1


@pytest.mark.parametrize("change", [{"email_verified": False}, {"email_verified": "true"}, {"email": ""}])
def test_google_needs_a_verified_address(anon, google, change):
    google.update(change)
    response = sign_in(anon)
    assert response.status_code == 400 and response.json()["code"] == "email_not_verified"
    assert not User.objects.exists()


def test_google_rejects_a_bad_token(anon, google):
    assert sign_in(anon, "forged").json()["code"] == "oauth_rejected"


def test_a_taken_username_gets_a_suffix(anon, google):
    make_user("carla")
    google["email"] = "carla@otra.com"
    sign_in(anon)
    assert User.objects.get(email="carla@otra.com").username.startswith("carla-")


def test_linking_a_password_account_removes_the_unproven_password(anon, google):
    user = make_user("carla")
    old = RefreshToken.for_user(user)
    old["iat"] -= 60  # a session opened a minute ago by whoever chose the password
    old_access = old.access_token
    old_access["iat"] = old["iat"]
    PushSubscription.objects.create(user=user, endpoint="https://fcm.googleapis.com/x", p256dh="k", auth="a")

    body = sign_in(anon).json()

    user.refresh_from_db()
    assert body["password_removed"] is True
    assert User.objects.count() == 1 and not user.has_usable_password()
    assert not PushSubscription.objects.exists()
    assert me(anon, str(old_access)).status_code == 401
    assert anon.post("/api/v1/auth/token/refresh/", {"refresh": str(old)}, format="json").status_code == 401
    assert me(anon, body["access"]).status_code == 200
    assert anon.post("/api/v1/auth/token/refresh/", {"refresh": body["refresh"]}, format="json").status_code == 200
    assert anon.post("/api/v1/auth/login/", {"username": "carla", "password": PASSWORD}, format="json").status_code == 401


def test_a_proven_password_is_kept(anon, google, github):
    user = make_user("carla")
    Profile.objects.create(user=user, email_verified_at="2026-01-01T00:00:00Z")  # recovered the password by e-mail
    assert sign_in(anon).json()["password_removed"] is False
    assert with_github(anon).json()["password_removed"] is False
    user.refresh_from_db()
    assert user.check_password(PASSWORD) and user.social_accounts.count() == 2


def test_admin_accounts_are_not_linked_by_address(anon, google):
    user = make_user("carla")
    user.is_staff = True
    user.save()
    assert sign_in(anon).status_code == 403
    user.refresh_from_db()
    assert user.check_password(PASSWORD) and not SocialAccount.objects.exists()


def test_an_inactive_account_stays_closed(anon, google):
    user = make_user("carla")
    user.is_active = False
    user.save()
    assert sign_in(anon).status_code == 403
    user.refresh_from_db()
    assert user.check_password(PASSWORD)


def test_github_uses_the_primary_verified_address(anon, github):
    response = with_github(anon)
    assert response.status_code == 200
    user = User.objects.get()
    assert (user.email, user.first_name) == ("carla@example.com", "carlita")
    assert SocialAccount.objects.get().provider_uid == "77"


@pytest.mark.parametrize("emails", [[], [{"email": "a@b.com", "primary": True, "verified": False}], [{"email": "a@b.com", "primary": False, "verified": True}]])
def test_github_without_a_verified_primary_address(anon, github, emails):
    github["/user/emails"] = emails
    assert with_github(anon).json()["code"] == "email_not_verified"
    assert not User.objects.exists()


def test_github_rejects_a_bad_code(anon, github):
    github["token"] = {"error": "bad_verification_code"}
    assert with_github(anon).json()["code"] == "oauth_rejected"


def test_github_rejects_another_redirect_address(anon, github):
    assert with_github(anon, "https://evil.example/auth/github/callback").status_code == 400
    assert not User.objects.exists()


def test_github_down(anon, github, monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError

    monkeypatch.setattr(oauth.requests, "post", fail)
    assert with_github(anon).status_code == 502


def test_not_configured(anon, settings):
    settings.GOOGLE_CLIENT_ID = settings.GITHUB_CLIENT_SECRET = ""
    assert sign_in(anon).status_code == 503
    assert with_github(anon).status_code == 503


def test_passwordless_account_can_create_a_password_and_then_delete_itself(anon, google, mailoutbox, settings):
    settings.DEBUG = True  # in tests the mail goes to memory, not to the console
    access = sign_in(anon).json()["access"]
    headers = {"HTTP_AUTHORIZATION": f"Bearer {access}"}
    refused = anon.delete("/api/v1/auth/me/", {"password": ""}, format="json", **headers)
    assert refused.status_code == 400
    anon.post("/api/v1/auth/password-reset/", {"email": "carla@example.com"}, format="json")
    link = mailoutbox[0].body.split("reset-password?")[1].split()[0]
    params = dict(part.split("=") for part in link.split("&"))
    assert anon.post("/api/v1/auth/password-reset/confirm/", {**params, "password": PASSWORD}, format="json").status_code == 200
    assert anon.get("/api/v1/auth/me/export/", **headers).json()["social_accounts"][0]["provider"] == "google"
    assert anon.delete("/api/v1/auth/me/", {"password": PASSWORD}, format="json", **headers).status_code == 204
    assert not SocialAccount.objects.exists()


@pytest.mark.parametrize(
    "scope,path",
    [("oauth", GOOGLE), ("auth", "/api/v1/auth/login/"), ("auth", "/api/v1/auth/register/"), ("password_reset", "/api/v1/auth/password-reset/")],
)
def test_public_endpoints_are_rate_limited(anon, google, monkeypatch, scope, path):
    cache.clear()
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {**ScopedRateThrottle.THROTTLE_RATES, scope: "3/hour"})
    statuses = [anon.post(path, {}, format="json").status_code for _ in range(4)]
    assert statuses[-1] == 429 and 429 not in statuses[:3]
    cache.clear()
