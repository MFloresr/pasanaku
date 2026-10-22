import pytest

from .conftest import PASSWORD, make_user

REGISTER = {"username": "carla", "email": "carla@example.com", "password": PASSWORD, "accept_privacy": True}


def test_register_creates_user_and_profile(anon):
    response = anon.post("/api/v1/auth/register/", REGISTER, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "carla" and "password" not in body
    assert body["profile"]["language"] == "es"


@pytest.mark.parametrize(
    "change",
    [{"password": "123"}, {"password": "password"}, {"email": "no-es-un-correo"}, {"username": ""}],
)
def test_register_rejects_bad_data(anon, change):
    assert anon.post("/api/v1/auth/register/", {**REGISTER, **change}, format="json").status_code == 400


def test_register_rejects_duplicates(anon):
    anon.post("/api/v1/auth/register/", REGISTER, format="json")
    assert anon.post("/api/v1/auth/register/", REGISTER, format="json").status_code == 400
    other = {**REGISTER, "username": "otra"}
    assert anon.post("/api/v1/auth/register/", other, format="json").status_code == 400  # same email


def test_login_with_username_or_email_and_refresh(anon, db):
    make_user("ana")
    by_name = anon.post("/api/v1/auth/login/", {"username": "ana", "password": PASSWORD}, format="json")
    by_mail = anon.post("/api/v1/auth/login/", {"email": "ANA@example.com", "password": PASSWORD}, format="json")
    assert by_name.status_code == 200 and by_mail.status_code == 200
    refreshed = anon.post("/api/v1/auth/token/refresh/", {"refresh": by_name.json()["refresh"]}, format="json")
    assert refreshed.status_code == 200 and refreshed.json()["access"]


def test_login_with_wrong_password_is_rejected(anon, db):
    make_user("ana")
    response = anon.post("/api/v1/auth/login/", {"username": "ana", "password": "mala"}, format="json")
    assert response.status_code == 401


def test_me_requires_login_and_returns_profile(anon, admin_client):
    assert anon.get("/api/v1/auth/me/").status_code == 401
    response = admin_client.get("/api/v1/auth/me/")
    assert response.status_code == 200 and response.json()["username"] == "ana"


def test_me_updates_profile(admin_client):
    response = admin_client.patch("/api/v1/auth/me/", {"first_name": "Ana", "profile": {"language": "en", "phone": "+34 600 000 000"}}, format="json")
    assert response.status_code == 200
    assert response.json()["display_name"] == "Ana" and response.json()["profile"]["language"] == "en"
    assert admin_client.patch("/api/v1/auth/me/", {"profile": {"phone": "abc"}}, format="json").status_code == 400


# --- Password recovery ------------------------------------------------------------------------


def _reset_link(message):
    import re

    return re.search(r"reset-password\?uid=([^&\s]+)&token=([^\s\"<]+)", message.body).groups()


def test_password_reset_sends_a_link_and_changes_the_password(anon, settings):
    from django.core import mail

    settings.FRONTEND_URL = "https://pasanaku.example.com"
    user = make_user("rosa")
    user.email = "rosa@example.com"
    user.save()
    response = anon.post("/api/v1/auth/password-reset/", {"email": "ROSA@example.com"}, format="json")
    assert response.status_code == 200 and len(mail.outbox) == 1
    assert "https://pasanaku.example.com/reset-password?uid=" in mail.outbox[0].body
    uid, token = _reset_link(mail.outbox[0])
    done = anon.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": token, "password": "Nueva-Clave-4821"}, format="json")
    assert done.status_code == 200
    assert anon.post("/api/v1/auth/login/", {"username": "rosa", "password": "Nueva-Clave-4821"}, format="json").status_code == 200
    assert anon.post("/api/v1/auth/login/", {"username": "rosa", "password": PASSWORD}, format="json").status_code == 401
    again = anon.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": token, "password": "Otra-Clave-7733"}, format="json")
    assert again.status_code == 400  # the link works once


def test_password_reset_does_not_reveal_which_emails_exist(anon):
    from django.core import mail

    response = anon.post("/api/v1/auth/password-reset/", {"email": "nadie@example.com"}, format="json")
    assert response.status_code == 200 and mail.outbox == []
    assert anon.post("/api/v1/auth/password-reset/", {"email": "no-es-un-correo"}, format="json").status_code == 400


def test_password_reset_rejects_weak_password_and_forged_links(anon):
    from django.core import mail

    user = make_user("sara")
    user.email = "sara@example.com"
    user.save()
    anon.post("/api/v1/auth/password-reset/", {"email": "sara@example.com"}, format="json")
    uid, token = _reset_link(mail.outbox[0])
    weak = anon.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": token, "password": "123"}, format="json")
    assert weak.status_code == 400
    forged = anon.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": "abc-123", "password": "Nueva-Clave-4821"}, format="json")
    assert forged.status_code == 400
    assert anon.post("/api/v1/auth/password-reset/confirm/", {"uid": "zzz", "token": token, "password": "Nueva-Clave-4821"}, format="json").status_code == 400


def test_password_reset_changes_nothing_but_the_password(anon):
    from django.core import mail
    from django.contrib.auth import get_user_model

    user = make_user("tina")
    user.email = "tina@example.com"
    user.save()
    before = get_user_model().objects.filter(pk=user.pk).values("username", "email", "first_name", "is_active", "is_staff", "is_superuser").get()
    anon.post("/api/v1/auth/password-reset/", {"email": "tina@example.com"}, format="json")
    uid, token = _reset_link(mail.outbox[0])
    anon.post("/api/v1/auth/password-reset/confirm/", {"uid": uid, "token": token, "password": "Nueva-Clave-4821"}, format="json")
    after = get_user_model().objects.filter(pk=user.pk).values("username", "email", "first_name", "is_active", "is_staff", "is_superuser").get()
    assert before == after
