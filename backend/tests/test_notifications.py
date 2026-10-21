import pytest

from pasanaku import inbox
from pasanaku.models import Contribution, Group, Notification, Round

from .conftest import client_for, make_user

BASE = "/api/v1/notifications/"


def pay_all(admin_client, round_):
    for c in round_.contributions.all():
        assert admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json").status_code == 200


# --- They are created when something happens ---------------------------------------------------


def test_starting_the_group_notifies_every_member_once_each(active_group):
    kinds = list(Notification.objects.values_list("type", flat=True))
    assert kinds.count("group_started") == 4 and kinds.count("turn_assigned") == 4
    assert set(Notification.objects.values_list("recipient", flat=True)).__len__() == 4
    turn = Notification.objects.filter(type="turn_assigned").first()
    assert turn.group_id == active_group["id"] and turn.round_id and "ronda" in turn.message and not turn.is_read and turn.read_at is None


def test_the_same_event_is_never_notified_twice(active_group):
    group = Group.objects.get(pk=active_group["id"])
    before = Notification.objects.count()
    inbox.group_started(group, group.rounds.select_related("beneficiary__user"))
    assert Notification.objects.count() == before


def test_recording_a_payment_notifies_the_beneficiary_and_the_payer(admin_client, admin_user, active_group, users):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    payer = first.contributions.exclude(membership__user=first.beneficiary.user).exclude(membership__user=admin_user).first()
    Notification.objects.all().delete()
    admin_client.patch(f"/api/v1/contributions/{payer.id}/", {"status": "pagado"}, format="json")
    got = {n.recipient_id: n for n in Notification.objects.filter(type="payment_received")}
    assert set(got) == {first.beneficiary.user_id, payer.membership.user_id}
    assert "ha pagado" in got[first.beneficiary.user_id].message and "se registró tu aporte" in got[payer.membership.user_id].message


def test_paying_again_after_undoing_does_not_duplicate(admin_client, active_group):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    c = first.contributions.exclude(membership__user=first.beneficiary.user).first()
    for status in ("pagado", "pendiente", "pagado"):
        admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": status}, format="json")
    assert Notification.objects.filter(type="payment_received").count() == Notification.objects.filter(type="payment_received").values("recipient").distinct().count()


def test_marking_pending_does_not_notify(admin_client, active_group):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    c = first.contributions.first()
    admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "retrasado"}, format="json")
    assert not Notification.objects.filter(type="payment_received").exists()


def test_closing_a_round_notifies_everybody_and_the_next_beneficiary(admin_client, active_group, django_capture_on_commit_callbacks):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    second = Round.objects.get(group_id=active_group["id"], number=2)
    pay_all(admin_client, first)
    with django_capture_on_commit_callbacks(execute=True):
        assert admin_client.post(f"/api/v1/rounds/{first.id}/close/").status_code == 200
    assert Notification.objects.filter(type="round_closed").count() == 4
    turn_now = Notification.objects.get(type="turn_assigned", dedupe_key=f"turn_now:{second.id}")
    assert turn_now.recipient_id == second.beneficiary.user_id


# --- The API -----------------------------------------------------------------------------------


def test_endpoints_need_login(anon, db):
    assert anon.get(BASE).status_code == 401
    assert anon.get(BASE + "unread-count/").status_code == 401
    assert anon.post(BASE + "read-all/").status_code == 401
    assert anon.post(BASE + "1/read/").status_code == 401


def test_list_is_paginated_newest_first_and_only_mine(admin_client, admin_user, db):
    other = make_user("otra")
    for i in range(25):
        inbox.notify(admin_user, "round_closed", f"Aviso {i}", "m", f"k{i}")
    inbox.notify(other, "round_closed", "De otra persona", "m", "x")
    data = admin_client.get(BASE).json()
    assert data["count"] == 25 and len(data["results"]) == 20 and data["next"]
    assert data["results"][0]["title"] == "Aviso 24"
    assert set(data["results"][0]) == {"id", "type", "title", "message", "group", "round", "is_read", "created_at", "read_at"}
    page2 = admin_client.get(BASE, {"page": 2}).json()
    assert len(page2["results"]) == 5 and all(r["title"] != "De otra persona" for r in page2["results"])


def test_unread_filter_and_count(admin_client, admin_user, db):
    first = inbox.notify(admin_user, "round_closed", "Uno", "m", "a")
    inbox.notify(admin_user, "round_closed", "Dos", "m", "b")
    assert admin_client.get(BASE + "unread-count/").json() == {"count": 2}
    admin_client.post(f"{BASE}{first.id}/read/")
    assert admin_client.get(BASE + "unread-count/").json() == {"count": 1}
    assert [n["title"] for n in admin_client.get(BASE, {"unread": "1"}).json()["results"]] == ["Dos"]


def test_reading_one_sets_read_at_and_is_idempotent(admin_client, admin_user, db):
    n = inbox.notify(admin_user, "round_closed", "Uno", "m", "a")
    first = admin_client.post(f"{BASE}{n.id}/read/").json()
    assert first["is_read"] is True and first["read_at"]
    again = admin_client.post(f"{BASE}{n.id}/read/").json()
    assert again["read_at"] == first["read_at"]


def test_a_user_cannot_read_or_mark_someone_elses_notification(admin_client, db):
    other = make_user("otra")
    theirs = inbox.notify(other, "round_closed", "Privado", "m", "a")
    assert admin_client.post(f"{BASE}{theirs.id}/read/").status_code == 404
    assert admin_client.post(f"{BASE}999999/read/").status_code == 404  # same answer as a missing one
    theirs.refresh_from_db()
    assert theirs.is_read is False
    assert "Privado" not in str(admin_client.get(BASE).json())
    assert admin_client.get(BASE + "unread-count/").json() == {"count": 0}


def test_read_all_only_touches_mine(admin_client, admin_user, db):
    other = make_user("otra")
    inbox.notify(admin_user, "round_closed", "Uno", "m", "a")
    inbox.notify(admin_user, "round_closed", "Dos", "m", "b")
    theirs = inbox.notify(other, "round_closed", "Tres", "m", "c")
    assert admin_client.post(BASE + "read-all/").json() == {"updated": 2}
    assert admin_client.get(BASE + "unread-count/").json() == {"count": 0}
    theirs.refresh_from_db()
    assert theirs.is_read is False
    assert client_for(other).get(BASE + "unread-count/").json() == {"count": 1}


def test_notifications_disappear_with_the_group(admin_client, draft_group, users, db):
    group = Group.objects.get(pk=draft_group["id"])
    inbox.notify(group.admin, "group_started", "x", "m", "g", group)
    group.delete()
    assert Notification.objects.count() == 0
    assert Contribution.objects.count() == 0
