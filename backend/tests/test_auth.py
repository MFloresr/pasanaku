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
