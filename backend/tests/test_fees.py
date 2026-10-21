from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone

from pasanaku import services
from pasanaku.models import Contribution, Group, Round

from .conftest import GROUP_DATA, client_for


def group_with(mode, value="0", grace=0, cap=None):
    return Group(late_fee_mode=mode, late_fee_value=Decimal(value), late_fee_grace_days=grace, late_fee_cap=Decimal(cap) if cap else None)


DUE = date(2026, 11, 10)
BASE = Decimal("50.00")


# --- The calculation --------------------------------------------------------------------------


def test_no_fee_when_the_group_has_none():
    assert services.calculate_late_fee(group_with("ninguna", "5"), BASE, DUE, DUE + timedelta(days=30)) == Decimal("0.00")


@pytest.mark.parametrize("days,expected", [(-3, "0.00"), (0, "0.00"), (1, "5.00"), (10, "5.00")])
def test_fixed_fee_is_charged_once_after_the_due_date(days, expected):
    fee = services.calculate_late_fee(group_with("fija", "5"), BASE, DUE, DUE + timedelta(days=days))
    assert fee == Decimal(expected)


@pytest.mark.parametrize("days,expected", [(1, "0.00"), (2, "0.00"), (3, "5.00"), (9, "5.00")])
def test_grace_days_come_first(days, expected):
    # 2 days of grace: paying 2 days late is free, the 3rd day is the first day of delay
    fee = services.calculate_late_fee(group_with("fija", "5", grace=2), BASE, DUE, DUE + timedelta(days=days))
    assert fee == Decimal(expected)


def test_percent_fee_is_a_share_of_the_contribution():
    assert services.calculate_late_fee(group_with("porcentaje", "10"), BASE, DUE, DUE + timedelta(days=1)) == Decimal("5.00")
    assert services.calculate_late_fee(group_with("porcentaje", "2.5"), BASE, DUE, DUE + timedelta(days=4)) == Decimal("1.25")


def test_per_day_fee_grows_every_day_and_respects_grace_and_cap():
    rules = group_with("por_dia", "2", grace=1, cap="7")
    fee = lambda d: services.calculate_late_fee(rules, BASE, DUE, DUE + timedelta(days=d))  # noqa: E731
    assert [fee(1), fee(2), fee(3), fee(4), fee(10)] == [Decimal("0.00"), Decimal("2.00"), Decimal("4.00"), Decimal("6.00"), Decimal("7.00")]


def test_fee_is_rounded_to_cents():
    assert services.calculate_late_fee(group_with("porcentaje", "3.33"), Decimal("10.00"), DUE, DUE + timedelta(days=1)) == Decimal("0.33")


# --- Configuring it per group -----------------------------------------------------------------


def create(admin_client, group_data, **rules):
    return admin_client.post("/api/v1/groups/", {**group_data, **rules}, format="json")


def test_a_group_starts_without_fees_and_with_reminders_on(admin_client, group_data):
    body = create(admin_client, group_data).json()
    assert body["late_fee_mode"] == "ninguna" and body["late_fee_value"] == "0.00" and body["late_fee_cap"] is None
    assert body["reminders_enabled"] is True and body["reminder_days_before"] == 2
    assert body["fees_pending_total"] == "0.00"


def test_each_group_has_its_own_rules(admin_client, group_data):
    a = create(admin_client, group_data, late_fee_mode="fija", late_fee_value="5", late_fee_grace_days=2).json()
    b = create(admin_client, group_data, late_fee_mode="porcentaje", late_fee_value="10", late_fee_cap="8", reminders_enabled=False, reminder_days_before=0).json()
    assert (a["late_fee_mode"], a["late_fee_value"], a["late_fee_grace_days"]) == ("fija", "5.00", 2)
    assert (b["late_fee_mode"], b["late_fee_value"], b["late_fee_cap"], b["reminders_enabled"], b["reminder_days_before"]) == ("porcentaje", "10.00", "8.00", False, 0)


@pytest.mark.parametrize(
    "rules",
    [
        {"late_fee_mode": "fija"},  # a fee needs an amount
        {"late_fee_mode": "fija", "late_fee_value": "0"},
        {"late_fee_mode": "porcentaje", "late_fee_value": "150"},
        {"late_fee_mode": "mensual", "late_fee_value": "5"},  # not a mode
        {"late_fee_mode": "fija", "late_fee_value": "-3"},
        {"late_fee_mode": "fija", "late_fee_value": "5", "late_fee_grace_days": 99},
        {"late_fee_mode": "por_dia", "late_fee_value": "1", "late_fee_cap": "0"},
        {"reminder_days_before": 40},
    ],
)
def test_nonsense_rules_are_rejected(admin_client, group_data, rules):
    assert create(admin_client, group_data, **rules).status_code == 400


def test_mode_none_forgets_the_value(admin_client, group_data):
    body = create(admin_client, group_data, late_fee_mode="ninguna", late_fee_value="9", late_fee_cap="20").json()
    assert body["late_fee_value"] == "0.00" and body["late_fee_cap"] is None


def test_fee_rules_can_change_in_draft_but_not_after_start(full_draft, admin_client):
    url = f"/api/v1/groups/{full_draft['id']}/"
    assert admin_client.patch(url, {"late_fee_mode": "fija", "late_fee_value": "4"}, format="json").status_code == 200
    admin_client.post(f"{url}start/", {}, format="json")
    assert admin_client.patch(url, {"late_fee_value": "9"}, format="json").status_code == 400  # fixed once it starts
    # Reminders can still be tuned while running
    ok = admin_client.patch(url, {"reminders_enabled": False, "reminder_days_before": 5}, format="json")
    assert ok.status_code == 200 and ok.json()["reminder_days_before"] == 5


def test_only_the_admin_can_change_the_rules(full_draft, users):
    assert client_for(users[0]).patch(f"/api/v1/groups/{full_draft['id']}/", {"late_fee_mode": "fija", "late_fee_value": "4"}, format="json").status_code == 403


# --- Life of a fee ----------------------------------------------------------------------------


@pytest.fixture
def fee_group(admin_client, group_data, users):
    """A running group with a fixed 5 fee and 1 day of grace, whose round 1 date is already 4 days ago."""
    data = {**group_data, **{k: GROUP_DATA[k] for k in ("name",)}, "late_fee_mode": "fija", "late_fee_value": "5", "late_fee_grace_days": 1}
    body = admin_client.post("/api/v1/groups/", data, format="json").json()
    for user in users:
        client_for(user).post("/api/v1/groups/join/", {"code": body["invite_code"]}, format="json")
    started = admin_client.post(f"/api/v1/groups/{body['id']}/start/", {}, format="json").json()
    Round.objects.filter(group_id=started["id"], number=1).update(scheduled_date=timezone.localdate() - timedelta(days=4))
    return started


def first_round(group):
    return Round.objects.get(group_id=group["id"], number=1)


def test_the_daily_job_marks_late_and_fines(fee_group):
    call_command("update_round_statuses")
    contributions = Contribution.objects.filter(round=first_round(fee_group))
    assert {c.status for c in contributions} == {"retrasado"}
    assert {(c.late_fee, c.fee_status) for c in contributions} == {(Decimal("5.00"), "pendiente")}
    # Future rounds are untouched
    assert not Contribution.objects.filter(round__number=2, round__group_id=fee_group["id"]).exclude(fee_status="sin_multa").exists()


def test_running_the_job_twice_does_not_fine_twice(fee_group):
    call_command("update_round_statuses")
    call_command("update_round_statuses")
    assert Contribution.objects.filter(round=first_round(fee_group), late_fee=Decimal("5.00")).count() == 4


def test_paying_late_freezes_the_fee(fee_group, admin_client):
    contribution = Contribution.objects.filter(round=first_round(fee_group)).first()
    body = admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pagado"}, format="json").json()
    assert body["status"] == "pagado" and body["late_fee"] == "5.00" and body["fee_status"] == "pendiente"
    # Later days do not change what was frozen
    services.assess_late_fees(timezone.localdate() + timedelta(days=20))
    contribution.refresh_from_db()
    assert contribution.late_fee == Decimal("5.00")


def test_paying_in_time_has_no_fee(fee_group, admin_client):
    Round.objects.filter(pk=first_round(fee_group).pk).update(scheduled_date=timezone.localdate())
    contribution = Contribution.objects.filter(round=first_round(fee_group)).first()
    body = admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pagado"}, format="json").json()
    assert body["late_fee"] == "0.00" and body["fee_status"] == "sin_multa"


def test_going_back_to_pending_recomputes_the_fee(fee_group, admin_client):
    Round.objects.filter(pk=first_round(fee_group).pk).update(scheduled_date=timezone.localdate())
    contribution = Contribution.objects.filter(round=first_round(fee_group)).first()
    admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pagado"}, format="json")
    Round.objects.filter(pk=first_round(fee_group).pk).update(scheduled_date=timezone.localdate() - timedelta(days=5))
    body = admin_client.patch(f"/api/v1/contributions/{contribution.id}/", {"status": "pendiente"}, format="json").json()
    assert body["late_fee"] == "5.00" and body["fee_status"] == "pendiente"


def fee_url(contribution):
    return f"/api/v1/contributions/{contribution.id}/fee/"


def test_admin_collects_or_waives_a_fee_and_it_becomes_final(fee_group, admin_client):
    call_command("update_round_statuses")
    one, two = list(Contribution.objects.filter(round=first_round(fee_group)))[:2]
    assert admin_client.post(fee_url(one), {"status": "cobrada"}, format="json").json()["fee_status"] == "cobrada"
    assert admin_client.post(fee_url(two), {"status": "perdonada"}, format="json").json()["fee_status"] == "perdonada"
    services.assess_late_fees(timezone.localdate() + timedelta(days=30))
    one.refresh_from_db(), two.refresh_from_db()
    assert (one.fee_status, two.fee_status) == ("cobrada", "perdonada")


def test_only_the_admin_manages_fees_and_only_if_there_is_one(fee_group, admin_client, users):
    call_command("update_round_statuses")
    one = Contribution.objects.filter(round=first_round(fee_group)).first()
    assert client_for(users[0]).post(fee_url(one), {"status": "perdonada"}, format="json").status_code == 403
    clean = Contribution.objects.filter(round__number=2, round__group_id=fee_group["id"]).first()
    assert admin_client.post(fee_url(clean), {"status": "cobrada"}, format="json").status_code == 409
    assert admin_client.post(fee_url(one), {"status": "sin_multa"}, format="json").status_code == 400


def test_a_pending_fee_does_not_block_closing_the_round(fee_group, admin_client):
    call_command("update_round_statuses")
    round_ = first_round(fee_group)
    for c in round_.contributions.all():
        admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json")
    assert admin_client.post(f"/api/v1/rounds/{round_.id}/close/").status_code == 200


def test_group_and_dashboard_show_the_fees(fee_group, admin_client, users):
    call_command("update_round_statuses")
    body = admin_client.get(f"/api/v1/groups/{fee_group['id']}/").json()
    assert body["fees_pending_total"] == "20.00" and body["fees_collected_total"] == "0.00"
    mine = Contribution.objects.get(round=first_round(fee_group), membership__user=users[0])
    admin_client.post(fee_url(mine), {"status": "cobrada"}, format="json")
    after = admin_client.get(f"/api/v1/groups/{fee_group['id']}/").json()
    assert after["fees_pending_total"] == "15.00" and after["fees_collected_total"] == "5.00"
    dash = client_for(users[1]).get("/api/v1/dashboard/").json()
    assert dash["fees_pending"] == [{"group": {"id": fee_group["id"], "name": fee_group["name"], "currency": "EUR"}, "count": 1, "total": "5.00"}]


def test_fee_events_are_in_the_activity_log(fee_group, admin_client):
    call_command("update_round_statuses")
    one = Contribution.objects.filter(round=first_round(fee_group)).first()
    admin_client.post(fee_url(one), {"status": "perdonada"}, format="json")
    actions = [a["action"] for a in admin_client.get(f"/api/v1/groups/{fee_group['id']}/activity/").json()]
    assert "fee_updated" in actions
