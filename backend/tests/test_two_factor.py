"""Second factor with an authenticator app. The clock of the codes is moved by hand."""

import pyotp
import pytest

from accounts import oauth, two_factor
from accounts.models import SocialAccount, TwoFactor

from .conftest import PASSWORD, make_user

BASE = "/api/v1/auth/2fa/"
LOGIN = "/api/v1/auth/login/"


class Clock:
    def __init__(self):
        self.t = 1_800_000_000.0

    def __call__(self):
        return self.t

    def code(self, secret):
        """The code the app shows now; the clock then moves on, as each code works once."""
        code = pyotp.TOTP(secret).at(int(self.t))
        self.t += 30
        return code


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(two_factor, "_now", clock)
    return clock


def bearer(access):
    return {"HTTP_AUTHORIZATION": f"Bearer {access}"}


def login(anon, password=PASSWORD):
    return anon.post(LOGIN, {"username": "carla", "password": password}, format="json")


def verify(anon, temp_token, code):
    return anon.post(BASE + "verify/", {"temp_token": temp_token, "code": code}, format="json")


@pytest.fixture
def account(anon, clock):
    """Carla with the second factor on."""
    user = make_user("carla")
    headers = bearer(login(anon).json()["access"])
    secret = anon.post(BASE + "setup/", {"password": PASSWORD}, format="json", **headers).json()["secret"]
    body = anon.post(BASE + "enable/", {"code": clock.code(secret)}, format="json", **headers).json()
    return {"user": user, "secret": secret, "codes": body["recovery_codes"], "access": body["access"]}


def test_setup_needs_the_password_and_does_nothing_until_a_code_confirms(anon, clock):
    make_user("carla")
    headers = bearer(login(anon).json()["access"])
    assert anon.post(BASE + "setup/", {"password": "otra"}, format="json", **headers).json()["code"] == "wrong_password"
    body = anon.post(BASE + "setup/", {"password": PASSWORD}, format="json", **headers).json()
    assert body["qr"].startswith("data:image/svg+xml") and body["secret"] not in TwoFactor.objects.get().secret
    assert "access" in login(anon).json()  # not active yet
    assert anon.post(BASE + "enable/", {"code": "000000"}, format="json", **headers).json()["code"] == "invalid_code"
    assert anon.get(BASE, **headers).json() == {"enabled": False, "recovery_codes_left": 0}


def test_enabling_gives_codes_and_closes_the_other_sessions(anon, clock):
    make_user("carla")
    old = login(anon).json()
    import time

    time.sleep(1.1)  # tokens carry whole seconds
    headers = bearer(old["access"])
    secret = anon.post(BASE + "setup/", {"password": PASSWORD}, format="json", **headers).json()["secret"]
    body = anon.post(BASE + "enable/", {"code": clock.code(secret)}, format="json", **headers).json()
    assert len(body["recovery_codes"]) == 10 and body["recovery_codes"][0] not in TwoFactor.objects.get().recovery_codes
    assert anon.get(BASE, **headers).status_code == 401
    assert anon.post("/api/v1/auth/token/refresh/", {"refresh": old["refresh"]}, format="json").status_code == 401
    assert anon.get(BASE, **bearer(body["access"])).json() == {"enabled": True, "recovery_codes_left": 10}


def test_the_password_is_no_longer_enough(anon, clock, account):
    body = login(anon).json()
    assert body["requires_2fa"] and "access" not in body and "refresh" not in body
    assert anon.get(BASE, **bearer(body["temp_token"])).status_code == 401  # the challenge is not a session
    tokens = verify(anon, body["temp_token"], clock.code(account["secret"])).json()
    assert anon.get(BASE, **bearer(tokens["access"])).status_code == 200


def test_a_code_works_only_once(anon, clock, account):
    temp = login(anon).json()["temp_token"]
    code = pyotp.TOTP(account["secret"]).at(int(clock.t))
    assert verify(anon, temp, code).status_code == 200
    assert verify(anon, temp, code).json()["code"] == "invalid_code"


def test_a_recovery_code_works_once_however_it_is_typed(anon, clock, account):
    temp = login(anon).json()["temp_token"]
    code = account["codes"][0].upper().replace("-", " ")
    assert verify(anon, temp, code).status_code == 200
    assert verify(anon, temp, code).json()["code"] == "invalid_code"
    assert TwoFactor.objects.get().recovery_codes and len(TwoFactor.objects.get().recovery_codes) == 9


def test_five_wrong_codes_lock_even_the_right_one(anon, clock, account):
    temp = login(anon).json()["temp_token"]
    statuses = [verify(anon, temp, "000000").status_code for _ in range(5)]
    assert statuses == [400, 400, 400, 400, 429]
    assert verify(anon, temp, clock.code(account["secret"])).status_code == 429
    TwoFactor.objects.update(locked_until=None)
    assert verify(anon, temp, clock.code(account["secret"])).status_code == 200


def test_the_challenge_expires_and_dies_with_the_password(anon, clock, account, monkeypatch):
    temp = login(anon).json()["temp_token"]
    assert verify(anon, temp + "x", clock.code(account["secret"])).json()["code"] == "expired_challenge"
    account["user"].set_password("Otra-Clave-2026")
    account["user"].save()
    assert verify(anon, temp, clock.code(account["secret"])).json()["code"] == "expired_challenge"
    monkeypatch.setattr(two_factor, "CHALLENGE_SECONDS", -1)
    fresh = login(anon, "Otra-Clave-2026").json()["temp_token"]
    assert verify(anon, fresh, clock.code(account["secret"])).json()["code"] == "expired_challenge"


def test_turning_it_off_needs_a_code(anon, clock, account):
    headers = bearer(account["access"])
    assert anon.post(BASE + "disable/", {"code": "000000"}, format="json", **headers).status_code == 400
    assert anon.post(BASE + "disable/", {"code": clock.code(account["secret"])}, format="json", **headers).status_code == 204
    assert "access" in login(anon).json()


def test_new_recovery_codes_cancel_the_old_ones(anon, clock, account):
    headers = bearer(account["access"])
    new = anon.post(BASE + "recovery-codes/", {"code": clock.code(account["secret"])}, format="json", **headers).json()["recovery_codes"]
    temp = login(anon).json()["temp_token"]
    assert verify(anon, temp, account["codes"][0]).status_code == 400
    assert verify(anon, temp, new[0]).status_code == 200


def test_google_does_not_skip_the_second_factor_nor_take_the_password(anon, clock, account, settings, monkeypatch):
    settings.GOOGLE_CLIENT_ID = "google-test-id"
    claims = {"sub": "g-1", "email": "carla@example.com", "email_verified": True}
    monkeypatch.setattr(oauth.id_token, "verify_oauth2_token", lambda *a, **k: dict(claims))
    body = anon.post("/api/v1/auth/oauth/google/", {"id_token": "good"}, format="json").json()
    assert body["requires_2fa"] and "access" not in body and body["password_removed"] is False
    assert not SocialAccount.objects.exists()  # not linked until the code
    account["user"].refresh_from_db()
    assert account["user"].check_password(PASSWORD)
    assert verify(anon, body["temp_token"], clock.code(account["secret"])).status_code == 200
    assert SocialAccount.objects.get().user == account["user"]
    again = anon.post("/api/v1/auth/oauth/google/", {"id_token": "good"}, format="json").json()
    assert again["requires_2fa"] and "access" not in again


def test_accounts_without_password_must_create_one_first(anon):
    user = make_user("carla")
    user.set_unusable_password()
    user.save()
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(user)
    assert client.post(BASE + "setup/", {"password": "x"}, format="json").json()["code"] == "password_required"


def test_deleting_the_account_removes_the_secret(anon, clock, account):
    headers = bearer(account["access"])
    assert anon.get("/api/v1/auth/me/export/", **headers).json()["two_factor_enabled_at"]
    assert anon.delete("/api/v1/auth/me/", {"password": PASSWORD}, format="json", **headers).status_code == 204
    assert not TwoFactor.objects.exists()
