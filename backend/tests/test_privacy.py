import pytest
from django.contrib.auth import get_user_model

from accounts.models import Profile
from pasanaku.models import Contribution, Group, Membership, Round

from .conftest import PASSWORD, client_for, make_user

User = get_user_model()
REGISTER = {"username": "carla", "email": "carla@example.com", "password": PASSWORD}


# --- Accepting the privacy policy -------------------------------------------------------------


def test_register_requires_accepting_the_privacy_policy(anon):
    assert anon.post("/api/v1/auth/register/", REGISTER, format="json").status_code == 400
    refused = anon.post("/api/v1/auth/register/", {**REGISTER, "accept_privacy": False}, format="json")
    assert refused.status_code == 400 and "accept_privacy" in refused.json()
    assert not User.objects.filter(username="carla").exists()


def test_the_acceptance_is_recorded_with_its_date(anon):
    anon.post("/api/v1/auth/register/", {**REGISTER, "accept_privacy": True}, format="json")
    assert Profile.objects.get(user__username="carla").privacy_accepted_at is not None


# --- Export (art. 15 and 20) ------------------------------------------------------------------


def test_export_has_the_users_data_and_only_theirs(active_group, admin_client, users):
    data = admin_client.get("/api/v1/auth/me/export/").json()
    assert data["account"]["username"] == "ana" and data["account"]["email"] == "ana@example.com"
    assert len(data["memberships"]) == 1 and len(data["contributions"]) == 4  # one contribution per round
    assert data["groups_administered"][0]["id"] == active_group["id"]
    assert {a["action"] for a in data["activity"]} >= {"group_created", "group_started"}
    assert "luis" not in str(data)  # nobody else's account data


def test_export_requires_login_and_is_a_download(anon, admin_client):
    assert anon.get("/api/v1/auth/me/export/").status_code == 401
    assert "attachment" in admin_client.get("/api/v1/auth/me/export/")["Content-Disposition"]


# --- Delete account (art. 17) -----------------------------------------------------------------


def delete(client, password=PASSWORD):
    return client.delete("/api/v1/auth/me/", {"password": password}, format="json")


def test_delete_needs_the_right_password(db):
    user = make_user("sola")
    response = delete(client_for(user), "mala")
    assert response.status_code == 400 and response.json()["code"] == "wrong_password"
    user.refresh_from_db()
    assert user.is_active and user.username == "sola"


def test_delete_anonymises_a_user_without_groups(db):
    user = make_user("sola")
    Profile.objects.create(user=user, phone="600000000", avatar_url="https://example.com/a.png")
    assert delete(client_for(user)).status_code == 204
    user.refresh_from_db()
    assert not user.is_active and not user.has_usable_password()
    assert user.username == f"deleted-{user.pk}" and user.email == "" and user.first_name == "Usuario eliminado"
    profile = Profile.objects.get(user=user)
    assert profile.phone == "" and profile.avatar_url == "" and profile.privacy_accepted_at is None


def test_the_deleted_account_cannot_log_in_again(anon, db):
    user = make_user("sola")
    delete(client_for(user))
    response = anon.post("/api/v1/auth/login/", {"username": "sola", "password": PASSWORD}, format="json")
    assert response.status_code == 401
    assert anon.post("/api/v1/auth/login/", {"email": "sola@example.com", "password": PASSWORD}, format="json").status_code == 401


def test_cannot_delete_while_in_a_running_pasanaku(active_group, users):
    response = delete(client_for(users[0]))
    assert response.status_code == 409 and response.json()["code"] == "active_groups"
    assert "Pasanaku de la oficina" in response.json()["detail"]
    users[0].refresh_from_db()
    assert users[0].is_active


def test_cannot_delete_while_administering_a_draft_group(draft_group, admin_client, admin_user):
    assert delete(admin_client).status_code == 409
    admin_user.refresh_from_db()
    assert admin_user.is_active


def test_admin_can_delete_after_cancelling_the_group(draft_group, admin_client, admin_user):
    admin_client.post(f"/api/v1/groups/{draft_group['id']}/cancel/")
    assert delete(admin_client).status_code == 204


def test_a_draft_member_is_removed_from_the_group_on_delete(full_draft, users):
    assert delete(client_for(users[0])).status_code == 204
    assert Membership.objects.get(user=users[0], group_id=full_draft["id"]).is_active is False


def test_the_other_members_keep_their_history_after_a_finished_pasanaku(active_group, admin_client, users):
    for number in range(1, 5):
        round_ = Round.objects.get(group_id=active_group["id"], number=number)
        for c in round_.contributions.all():
            admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json")
        assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 200
    assert Group.objects.get(pk=active_group["id"]).status == "finalizado"
    assert delete(client_for(users[0])).status_code == 204
    # The rounds and contributions stay (the group keeps its history) under the anonymised identity
    assert Contribution.objects.filter(round__group_id=active_group["id"]).count() == 16
    history = admin_client.get(f"/api/v1/groups/{active_group['id']}/history/").json()
    names = {c["membership"]["user"]["display_name"] for r in history["rounds"] for c in r["contributions"]}
    assert "Usuario eliminado" in names and "luis" not in str(history)


def test_a_weak_password_error_is_attached_to_the_password_field(anon):
    response = anon.post("/api/v1/auth/register/", {"username": "prueba_rgpd", "email": "r@example.com", "password": "Prueba-RGPD-2026", "accept_privacy": True}, format="json")
    assert response.status_code == 400 and "password" in response.json() and "non_field_errors" not in response.json()
