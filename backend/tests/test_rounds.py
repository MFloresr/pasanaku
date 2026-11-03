from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from pasanaku import services
from pasanaku.models import Contribution, Group, Membership, Round

from .conftest import client_for, make_user


def pay_all(admin_client, round_id):
    for contribution in admin_client.get(f"/api/v1/rounds/{round_id}/").json()["contributions"]:
        assert admin_client.patch(f"/api/v1/contributions/{contribution['id']}/", {"status": "pagado"}, format="json").status_code == 200


# --- Starting --------------------------------------------------------------------------------


def test_cannot_start_with_fewer_than_two_participants(draft_group, admin_client):
    response = admin_client.post(f"/api/v1/groups/{draft_group['id']}/start/", {}, format="json")
    assert response.status_code == 400 and response.json()["code"] == "not_enough_members"


def test_start_generates_one_round_per_participant(active_group, admin_client):
    assert active_group["status"] == "activo" and active_group["rounds_total"] == 4
    rounds = admin_client.get(f"/api/v1/groups/{active_group['id']}/rounds/").json()
    assert [r["number"] for r in rounds] == [1, 2, 3, 4]
    assert [r["status"] for r in rounds] == ["en_curso", "pendiente", "pendiente", "pendiente"]
    assert len({r["beneficiary"]["id"] for r in rounds}) == 4  # one beneficiary per round, nobody twice
    for round_ in rounds:
        assert round_["total_count"] == 4 and round_["paid_count"] == 0
        assert {c["status"] for c in round_["contributions"]} == {"pendiente"}
        assert {c["amount"] for c in round_["contributions"]} == {"50.00"}


def test_round_dates_follow_the_frequency(active_group, admin_client):
    rounds = admin_client.get(f"/api/v1/groups/{active_group['id']}/rounds/").json()
    start = Group.objects.get(pk=active_group["id"]).start_date
    assert [r["scheduled_date"] for r in rounds] == [str(services.add_period(start, "mensual", i)) for i in range(4)]


@pytest.mark.parametrize(
    "frequency,steps,expected",
    [
        ("semanal", 2, date(2026, 1, 29)),
        ("quincenal", 2, date(2026, 2, 12)),
        ("mensual", 1, date(2026, 2, 28)),  # the 31st is clipped to the end of February
        ("mensual", 12, date(2027, 1, 31)),
    ],
)
def test_add_period(frequency, steps, expected):
    start = date(2026, 1, 15) if frequency in ("semanal", "quincenal") else date(2026, 1, 31)
    assert services.add_period(start, frequency, steps) == expected


def test_random_order_assigns_every_position(active_group, admin_client):
    members = Membership.objects.filter(group_id=active_group["id"])
    assert sorted(m.order for m in members) == [1, 2, 3, 4]


def test_manual_order_is_respected(full_draft, admin_client):
    members = list(Membership.objects.filter(group_id=full_draft["id"]).order_by("-joined_at"))
    ids = [m.id for m in members]  # reversed join order
    assert admin_client.post(f"/api/v1/groups/{full_draft['id']}/order/", {"memberships": ids}, format="json").status_code == 200
    started = admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {"order_mode": "manual"}, format="json")
    assert started.status_code == 200
    rounds = admin_client.get(f"/api/v1/groups/{full_draft['id']}/rounds/").json()
    assert [r["beneficiary"]["id"] for r in rounds] == ids


def test_manual_start_needs_an_order(full_draft, admin_client):
    response = admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {"order_mode": "manual"}, format="json")
    assert response.status_code == 400 and response.json()["code"] == "order_not_set"


def test_order_must_list_everyone_once(full_draft, admin_client):
    ids = list(Membership.objects.filter(group_id=full_draft["id"]).values_list("id", flat=True))
    url = f"/api/v1/groups/{full_draft['id']}/order/"
    assert admin_client.post(url, {"memberships": ids[:-1]}, format="json").status_code == 400
    assert admin_client.post(url, {"memberships": ids + [ids[0]]}, format="json").status_code == 400


def test_order_cannot_change_after_start(active_group, admin_client):
    ids = list(Membership.objects.filter(group_id=active_group["id"]).values_list("id", flat=True))
    assert admin_client.post(f"/api/v1/groups/{active_group['id']}/order/", {"memberships": ids}, format="json").status_code == 409


def test_start_twice_is_rejected(active_group, admin_client):
    assert admin_client.post(f"/api/v1/groups/{active_group['id']}/start/", {}, format="json").status_code == 409


# --- Admin-only actions ----------------------------------------------------------------------


def test_only_admin_starts_orders_and_closes(full_draft, users, admin_client):
    luis = client_for(users[0])
    ids = list(Membership.objects.filter(group_id=full_draft["id"]).values_list("id", flat=True))
    assert luis.post(f"/api/v1/groups/{full_draft['id']}/start/", {}, format="json").status_code == 403
    assert luis.post(f"/api/v1/groups/{full_draft['id']}/order/", {"memberships": ids}, format="json").status_code == 403
    admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {}, format="json")
    round_ = Round.objects.get(group_id=full_draft["id"], number=1)
    pay_all(admin_client, round_.id)
    stranger = next(u for u in users if u != round_.beneficiary.user)
    assert client_for(stranger).post(f"/api/v1/rounds/{round_.id}/close/").status_code == 403
    assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 200


def test_beneficiary_closes_own_round(full_draft, users, admin_client):
    admin_client.post(f"/api/v1/groups/{full_draft['id']}/start/", {}, format="json")
    round_ = Round.objects.get(group_id=full_draft["id"], number=1)
    pay_all(admin_client, round_.id)
    beneficiary = round_.beneficiary.user
    if beneficiary == round_.group.admin:
        pytest.skip("la persona que cobra es el administrador")
    assert client_for(beneficiary).post(f"/api/v1/rounds/{round_.id}/close/").status_code == 200


def test_outsider_cannot_reach_rounds_or_contributions(active_group, admin_client):
    outsider = client_for(make_user("intruso"))
    round_ = Round.objects.get(group_id=active_group["id"], number=1)
    contribution = round_.contributions.first()
    assert outsider.get(f"/api/v1/rounds/{round_.id}/").status_code == 404
    assert outsider.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 404
    assert outsider.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pagado"}, format="json").status_code == 404


# --- Closing rounds --------------------------------------------------------------------------


def test_cannot_close_with_pending_contributions(active_group, admin_client):
    round_ = Round.objects.get(group_id=active_group["id"], number=1)
    response = admin_client.post(f"/api/v1/rounds/{round_.id}/close/")
    assert response.status_code == 409 and response.json()["code"] == "open_contributions"
    first = round_.contributions.first()
    admin_client.patch(f"/api/v1/contributions/{first.id}/", {"status": "pagado"}, format="json")
    assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 409  # still 3 open


def test_cannot_close_with_late_contributions(active_group, admin_client):
    round_ = Round.objects.get(group_id=active_group["id"], number=1)
    for contribution in round_.contributions.all()[1:]:
        admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pagado"}, format="json")
    late = round_.contributions.first()
    admin_client.patch(f"/api/v1/contributions/{late.id}/", {"status": "retrasado"}, format="json")
    assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 409


def test_cannot_skip_to_a_later_round(active_group, admin_client):
    second = Round.objects.get(group_id=active_group["id"], number=2)
    response = admin_client.post(f"/api/v1/rounds/{second.id}/close/")
    assert response.status_code == 409 and response.json()["code"] == "invalid_state"


def test_closing_records_the_collector_and_opens_the_next_round(active_group, admin_client):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    pay_all(admin_client, first.id)
    body = admin_client.post(f"/api/v1/rounds/{first.id}/close/").json()
    assert body["status"] == "cerrada" and body["closed_at"]
    assert body["collector"]["id"] == body["beneficiary"]["id"]
    assert Round.objects.get(group_id=active_group["id"], number=2).status == "en_curso"
    assert admin_client.post(f"/api/v1/rounds/{first.id}/close/").status_code == 409  # already closed


def test_closed_round_contributions_are_frozen(active_group, admin_client):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    pay_all(admin_client, first.id)
    admin_client.post(f"/api/v1/rounds/{first.id}/close/")
    contribution = first.contributions.first()
    assert admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pendiente"}, format="json").status_code == 409


def test_group_finishes_after_the_last_round(active_group, admin_client):
    for number in range(1, 5):
        round_ = Round.objects.get(group_id=active_group["id"], number=number)
        pay_all(admin_client, round_.id)
        assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 200
    assert Group.objects.get(pk=active_group["id"]).status == "finalizado"
    history = admin_client.get(f"/api/v1/groups/{active_group['id']}/history/").json()
    assert [r["status"] for r in history["rounds"]] == ["cerrada"] * 4
    assert all(r["collector"] for r in history["rounds"])


# --- Contributions ---------------------------------------------------------------------------


def test_member_cannot_mark_without_self_payment(active_group, users):
    luis = client_for(users[0])
    mine = Contribution.objects.get(round__group_id=active_group["id"], round__number=1, membership__user=users[0])
    response = luis.patch(f"/api/v1/contributions/{mine.id}/", {"status": "pagado"}, format="json")
    assert response.status_code == 403


def test_member_marks_own_contribution_when_allowed(active_group, admin_client, users):
    admin_client.patch(f"/api/v1/groups/{active_group['id']}/", {"allows_self_payment": True}, format="json")
    luis = client_for(users[0])
    mine = Contribution.objects.get(round__group_id=active_group["id"], round__number=1, membership__user=users[0])
    other = Contribution.objects.get(round__group_id=active_group["id"], round__number=1, membership__user=users[1])
    body = luis.patch(f"/api/v1/contributions/{mine.id}/", {"status": "pagado"}, format="json").json()
    assert body["status"] == "pagado" and body["paid_at"] and body["recorded_by"]["username"] == "luis"
    assert luis.patch(f"/api/v1/contributions/{other.id}/", {"status": "pagado"}, format="json").status_code == 403
    assert luis.patch(f"/api/v1/contributions/{mine.id}/", {"status": "retrasado"}, format="json").status_code == 403
    assert luis.patch(f"/api/v1/contributions/{mine.id}/", {"status": "pendiente"}, format="json").json()["paid_at"] is None


def test_contribution_status_must_be_valid(active_group, admin_client):
    contribution = Contribution.objects.filter(round__group_id=active_group["id"]).first()
    assert admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "regalado"}, format="json").status_code == 400


def test_contributions_of_a_future_round_are_admin_only(active_group, admin_client, users):
    admin_client.patch(f"/api/v1/groups/{active_group['id']}/", {"allows_self_payment": True}, format="json")
    mine = Contribution.objects.get(round__group_id=active_group["id"], round__number=3, membership__user=users[0])
    assert client_for(users[0]).patch(f"/api/v1/contributions/{mine.id}/", {"status": "pagado"}, format="json").status_code == 409


# --- Late contributions command --------------------------------------------------------------


def test_update_round_statuses_marks_late_and_never_closes(active_group, admin_client, db):
    group = Group.objects.get(pk=active_group["id"])
    first = group.rounds.get(number=1)
    first.scheduled_date = timezone.localdate() - timedelta(days=3)
    first.save()
    paid = first.contributions.first()
    admin_client.patch(f"/api/v1/contributions/{paid.id}/", {"status": "pagado"}, format="json")
    call_command("update_round_statuses")
    statuses = sorted(first.contributions.values_list("status", flat=True))
    assert statuses == ["pagado", "retrasado", "retrasado", "retrasado"]
    first.refresh_from_db()
    assert first.status == "en_curso"  # nothing is closed automatically
    assert group.rounds.get(number=2).contributions.filter(status="retrasado").count() == 0  # future round untouched


def test_late_command_ignores_draft_and_closed(draft_group, db):
    call_command("update_round_statuses")  # nothing to do, must not fail
    assert Contribution.objects.count() == 0


# --- Dashboard -------------------------------------------------------------------------------


def test_dashboard_summarises_payments_and_collections(active_group, admin_client, admin_user):
    empty = client_for(make_user("sola")).get("/api/v1/dashboard/").json()
    assert empty["active_groups"] == 0 and empty["next_payment"] is None and empty["next_collection"] is None
    data = admin_client.get("/api/v1/dashboard/").json()
    assert data["active_groups"] == 1
    assert data["next_payment"]["amount"] == "50.00" and data["next_payment"]["round_number"] == 1
    assert data["next_collection"]["amount"] == "200.00"
    first = Round.objects.get(group_id=active_group["id"], number=1)
    pay_all(admin_client, first.id)
    admin_client.post(f"/api/v1/rounds/{first.id}/close/")
    after = admin_client.get("/api/v1/dashboard/").json()
    assert after["total_contributed"] == "50.00"
    expected = "200.00" if first.beneficiary.user_id == admin_user.id else "0.00"
    assert after["total_received"] == expected


def test_history_lists_rounds_with_dates_and_statuses(active_group, admin_client):
    body = admin_client.get(f"/api/v1/groups/{active_group['id']}/history/").json()
    assert body["group"]["name"] and len(body["rounds"]) == 4
    assert {"beneficiary", "scheduled_date", "closed_at", "status", "contributions"} <= set(body["rounds"][0])
