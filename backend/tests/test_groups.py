from datetime import timedelta

import pytest
from django.utils import timezone

from pasanaku.models import ActivityLog, Group

from .conftest import client_for, make_user


def test_create_group_makes_creator_admin_and_member(admin_client, admin_user, group_data):
    response = admin_client.post("/api/v1/groups/", group_data, format="json")
    assert response.status_code == 201
    body = response.json()
    assert body["is_admin"] and body["admin"]["id"] == admin_user.id
    assert body["status"] == "borrador" and body["members_count"] == 1
    assert len(body["invite_code"]) == 8
    assert ActivityLog.objects.filter(group_id=body["id"], action="group_created").exists()


@pytest.mark.parametrize(
    "change",
    [
        {"amount": "0"},
        {"amount": "-5"},
        {"frequency": "diaria"},
        {"max_participants": 1},
        {"max_participants": 500},
        {"currency": "euros"},
        {"start_date": "2020-01-01"},
        {"name": "ab"},
    ],
)
def test_create_group_validates_input(admin_client, group_data, change):
    assert admin_client.post("/api/v1/groups/", {**group_data, **change}, format="json").status_code == 400


def test_currency_is_normalised_and_configurable(admin_client, group_data):
    body = admin_client.post("/api/v1/groups/", {**group_data, "currency": "usd"}, format="json").json()
    assert body["currency"] == "USD"


def test_default_currency_is_eur(admin_client, group_data):
    del group_data["currency"]
    assert admin_client.post("/api/v1/groups/", group_data, format="json").json()["currency"] == "EUR"


def test_only_members_see_a_group(draft_group, users):
    outsider = client_for(users[0])
    assert outsider.get(f"/api/v1/groups/{draft_group['id']}/").status_code == 404
    assert outsider.get("/api/v1/groups/").json() == []
    assert outsider.get(f"/api/v1/groups/{draft_group['id']}/activity/").status_code == 404


def test_join_with_code(draft_group, users):
    luis = client_for(users[0])
    response = luis.post("/api/v1/groups/join/", {"code": draft_group["invite_code"].lower()}, format="json")
    assert response.status_code == 200
    body = response.json()
    assert body["members_count"] == 2 and body["is_admin"] is False
    assert body["invite_code"] is None  # only the admin sees the code
    assert len(luis.get("/api/v1/groups/").json()) == 1


def test_cannot_join_twice_or_with_unknown_code(draft_group, users):
    luis = client_for(users[0])
    luis.post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json")
    again = luis.post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json")
    assert again.status_code == 400 and again.json()["code"] == "already_member"
    assert luis.post("/api/v1/groups/join/", {"code": "NOEXISTE"}, format="json").status_code == 404
    admin_again = client_for(Group.objects.get(pk=draft_group["id"]).admin)
    assert admin_again.post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json").status_code == 400


def test_cannot_join_a_full_group(admin_client, group_data, users):
    group = admin_client.post("/api/v1/groups/", {**group_data, "max_participants": 2}, format="json").json()
    assert client_for(users[0]).post("/api/v1/groups/join/", {"code": group["invite_code"]}, format="json").status_code == 200
    full = client_for(users[1]).post("/api/v1/groups/join/", {"code": group["invite_code"]}, format="json")
    assert full.status_code == 400 and full.json()["code"] == "group_full"


def test_regenerate_invite_code_is_admin_only(draft_group, admin_client, users):
    luis = client_for(users[0])
    luis.post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json")
    assert luis.post(f"/api/v1/groups/{draft_group['id']}/invite-code/").status_code == 403
    new = admin_client.post(f"/api/v1/groups/{draft_group['id']}/invite-code/")
    assert new.status_code == 200 and new.json()["invite_code"] != draft_group["invite_code"]
    old = client_for(users[1]).post("/api/v1/groups/join/", {"code": draft_group["invite_code"]}, format="json")
    assert old.status_code == 404


def test_edit_group_only_admin_and_terms_only_in_draft(full_draft, admin_client, users):
    url = f"/api/v1/groups/{full_draft['id']}/"
    assert client_for(users[0]).patch(url, {"name": "Hackeado"}, format="json").status_code == 403
    assert admin_client.patch(url, {"name": "Nuevo nombre", "amount": "75.00"}, format="json").status_code == 200
    assert admin_client.patch(url, {"max_participants": 3}, format="json").status_code == 400  # already 4 members
    admin_client.post(f"{url}start/", {}, format="json")
    assert admin_client.patch(url, {"amount": "10.00"}, format="json").status_code == 400
    assert admin_client.patch(url, {"allows_self_payment": True}, format="json").status_code == 200


def test_leave_and_rejoin_before_start(full_draft, users):
    luis = client_for(users[0])
    assert luis.post(f"/api/v1/groups/{full_draft['id']}/leave/").status_code == 204
    assert luis.get(f"/api/v1/groups/{full_draft['id']}/").status_code == 404
    assert luis.post("/api/v1/groups/join/", {"code": "X"}, format="json").status_code == 404
    group = Group.objects.get(pk=full_draft["id"])
    assert luis.post("/api/v1/groups/join/", {"code": group.invite_code}, format="json").status_code == 200


def test_admin_cannot_leave(draft_group, admin_client):
    assert admin_client.post(f"/api/v1/groups/{draft_group['id']}/leave/").status_code == 400


def test_cannot_leave_after_start(active_group, users):
    response = client_for(users[0]).post(f"/api/v1/groups/{active_group['id']}/leave/")
    assert response.status_code == 409


def test_admin_cancels_only_before_start(draft_group, admin_client, full_draft):
    url = f"/api/v1/groups/{full_draft['id']}/cancel/"
    assert client_for(make_user("intruso")).post(url).status_code == 404
    assert admin_client.post(url).json()["status"] == "cancelado"
    assert admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {}, format="json").status_code == 409


def test_cannot_cancel_after_start(active_group, admin_client):
    assert admin_client.post(f"/api/v1/groups/{active_group['id']}/cancel/").status_code == 409


def test_activity_log_records_actions_with_user_and_date(full_draft, admin_client):
    actions = [a["action"] for a in admin_client.get(f"/api/v1/groups/{full_draft['id']}/activity/").json()]
    assert actions.count("member_joined") == 3 and "group_created" in actions
    entry = admin_client.get(f"/api/v1/groups/{full_draft['id']}/activity/").json()[0]
    assert entry["created_at"] and entry["user"]["username"]


def test_start_date_in_the_past_is_not_accepted_but_today_is(admin_client, group_data):
    today = {**group_data, "start_date": str(timezone.localdate())}
    assert admin_client.post("/api/v1/groups/", today, format="json").status_code == 201
    yesterday = {**group_data, "start_date": str(timezone.localdate() - timedelta(days=1))}
    assert admin_client.post("/api/v1/groups/", yesterday, format="json").status_code == 400
