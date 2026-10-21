import csv
import io
import re
from datetime import date

import pytest

from pasanaku.models import ActivityLog, Contribution, Group, Round

from .conftest import client_for, make_user


def url(group, kind):
    return f"/api/v1/groups/{group['id']}/export/{kind}/"


def body(response) -> str:
    return b"".join(response.streaming_content).decode("utf-8")


def rows(response):
    return list(csv.reader(io.StringIO(body(response).lstrip("﻿")), delimiter=";"))


@pytest.fixture
def played(admin_client, active_group):
    """Round 1 paid by everybody and closed; round 2 left in progress with one payment."""
    first = Round.objects.get(group_id=active_group["id"], number=1)
    for c in first.contributions.all():
        assert admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json").status_code == 200
    assert admin_client.post(f"/api/v1/rounds/{first.id}/close/").status_code == 200
    return active_group


# --- Who can export ---------------------------------------------------------------------------


def test_export_needs_login(anon, played):
    assert anon.get(url(played, "csv")).status_code == 401
    assert anon.get(url(played, "pdf")).status_code == 401


@pytest.mark.parametrize("kind", ["csv", "pdf"])
def test_someone_outside_the_group_cannot_export(played, kind, db):
    outsider = client_for(make_user("intruso"))
    assert outsider.get(url(played, kind)).status_code == 404  # same answer as a group that does not exist


def test_a_participant_can_export_csv(played, users):
    response = client_for(users[0]).get(url(played, "csv"))
    assert response.status_code == 200
    assert rows(response)[0][0] == "Ronda"


def test_a_participant_can_export_pdf(played, users):
    assert client_for(users[0]).get(url(played, "pdf")).status_code == 200


def test_someone_who_left_cannot_export(played, users):
    user = users[0]
    client = client_for(user)
    Group.objects.get(pk=played["id"]).memberships.filter(user=user).update(is_active=False)
    assert client.get(url(played, "csv")).status_code == 404


# --- CSV --------------------------------------------------------------------------------------


def test_admin_exports_csv_with_the_right_headers(admin_client, played):
    response = admin_client.get(url(played, "csv"))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    disposition = response["Content-Disposition"]
    assert disposition.startswith('attachment; filename="pasanaku-pasanaku-de-la-oficina-') and disposition.endswith('.csv"')
    text = body(response)
    assert text.startswith("﻿")  # BOM so Excel reads the accents
    header = rows_from(text)[0]
    assert header[:9] == ["Ronda", "Fecha programada", "Fecha de cierre", "Beneficiario", "Participante", "Importe", "Estado del aporte", "Fecha de pago", "Registrado por"]


def rows_from(text):
    return list(csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=";"))


def test_csv_has_one_row_per_contribution_and_a_summary(admin_client, played):
    table = rows(admin_client.get(url(played, "csv")))
    data = [r for r in table[1:] if r and r[0].isdigit()]
    assert len(data) == 16  # 4 participants x 4 rounds
    assert data[0][5] == "50,00" and data[0][6] == "pagado" and data[0][2] != ""  # decimal comma, round 1 closed
    summary = {r[0]: r[1:] for r in table if r and not r[0].isdigit() and r[0] != "Ronda"}
    assert summary["Total aportado"] == ["200,00", "EUR"]
    assert summary["Rondas cerradas"] == ["1"]
    assert summary["Aportes pendientes"] == ["12"]
    assert summary["Aportes retrasados"] == ["0"]
    received = table[table.index(["Total recibido por beneficiario"]) + 1:]
    assert len(received) == 1 and received[0][1:] == ["200,00", "EUR"]  # only round 1 is closed


def test_csv_neutralises_formulas_in_names(admin_client, played, users):
    users[0].first_name = "=HYPERLINK(1)"
    users[0].save()
    assert "'=HYPERLINK(1)" in body(admin_client.get(url(played, "csv")))


def test_csv_does_not_leak_emails(admin_client, played):
    assert "@" not in body(admin_client.get(url(played, "csv")))


def test_export_is_logged(admin_client, played):
    admin_client.get(url(played, "csv"))
    assert ActivityLog.objects.filter(group_id=played["id"], action="history_exported").count() == 1


# --- Filters ----------------------------------------------------------------------------------


def test_filter_by_date_range(admin_client, played):
    second = Round.objects.get(group_id=played["id"], number=2)
    only_second = rows(admin_client.get(url(played, "csv"), {"from": second.scheduled_date.isoformat(), "to": second.scheduled_date.isoformat()}))
    assert {r[0] for r in only_second[1:] if r and r[0].isdigit()} == {"2"}
    from_second = rows(admin_client.get(url(played, "csv"), {"from": second.scheduled_date.isoformat()}))
    assert {r[0] for r in from_second[1:] if r and r[0].isdigit()} == {"2", "3", "4"}
    only_first = rows(admin_client.get(url(played, "csv"), {"to": Round.objects.get(group_id=played["id"], number=1).scheduled_date.isoformat()}))
    assert {r[0] for r in only_first[1:] if r and r[0].isdigit()} == {"1"}
    nothing = rows(admin_client.get(url(played, "csv"), {"from": "2099-01-01"}))
    assert not [r for r in nothing[1:] if r and r[0].isdigit()]


def test_filter_by_round_and_contribution_status(admin_client, played):
    closed = rows(admin_client.get(url(played, "csv"), {"round_status": "cerrada"}))
    assert {r[0] for r in closed[1:] if r and r[0].isdigit()} == {"1"}
    pending = rows(admin_client.get(url(played, "csv"), {"contribution_status": "pendiente"}))
    data = [r for r in pending[1:] if r and r[0].isdigit()]
    assert len(data) == 12 and {r[6] for r in data} == {"pendiente"}


@pytest.mark.parametrize("kind", ["csv", "pdf"])
@pytest.mark.parametrize(
    "params,field",
    [
        ({"from": "30/11/2026"}, "from"),
        ({"to": "2026-02-31"}, "to"),
        ({"from": "2026-12-01", "to": "2026-01-01"}, "to"),
        ({"round_status": "inventado"}, "round_status"),
        ({"contribution_status": "inventado"}, "contribution_status"),
    ],
)
def test_invalid_parameters_are_a_clear_400(admin_client, played, kind, params, field):
    response = admin_client.get(url(played, kind), params)
    assert response.status_code == 400
    assert field in response.json()
    assert response.json()["code"] == "validation_error"


def test_blank_parameters_are_ignored(admin_client, played):
    assert admin_client.get(url(played, "csv"), {"from": "", "round_status": ""}).status_code == 200


# --- PDF --------------------------------------------------------------------------------------


def test_admin_exports_a_pdf(admin_client, played):
    response = admin_client.get(url(played, "pdf"))
    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"].startswith('attachment; filename="pasanaku-pasanaku-de-la-oficina-') and response["Content-Disposition"].endswith('.pdf"')
    assert response.content.startswith(b"%PDF") and response.content.rstrip().endswith(b"%%EOF")


def test_pdf_survives_accents_and_odd_characters(admin_client, played, users):
    Group.objects.filter(pk=played["id"]).update(name="Ahorro <ñandú> & café 日本")
    users[0].first_name = "José <b>Ñ</b> 😀"
    users[0].save()
    response = admin_client.get(url(played, "pdf"), {"from": "2020-01-01", "contribution_status": "pagado"})
    assert response.status_code == 200 and response.content.startswith(b"%PDF")
    assert "ahorro-nandu-cafe" in response["Content-Disposition"]  # accents and symbols are stripped from the file name


def test_pdf_with_no_matching_data_is_still_a_document(admin_client, played):
    response = admin_client.get(url(played, "pdf"), {"from": "2099-01-01"})
    assert response.status_code == 200 and response.content.startswith(b"%PDF")


def test_pdf_of_a_long_history_has_several_pages(admin_client, admin_user, db):
    from datetime import timedelta

    from pasanaku import exports

    group = Group.objects.create(name="Grande", admin=admin_user, amount="10.00", frequency="semanal", start_date=date(2026, 1, 1), max_participants=20, invite_code="BIGONE", status="activo")
    members = [group.memberships.create(user=admin_user, order=1)] + [group.memberships.create(user=make_user(f"u{i}"), order=i + 2) for i in range(14)]
    for n, m in enumerate(members, start=1):
        r = Round.objects.create(group=group, number=n, beneficiary=m, scheduled_date=date(2026, 1, 1) + timedelta(days=7 * n))
        for p in members:
            Contribution.objects.create(round=r, membership=p, amount="10.00")
    data = exports.pdf_bytes(group, exports.Filters(), admin_user)
    assert len(re.findall(rb"/Type\s*/Page(?![a-z])", data)) >= 3


def test_export_is_rate_limited(admin_client, played, settings):
    from django.core.cache import cache

    cache.clear()
    from rest_framework.throttling import ScopedRateThrottle

    ScopedRateThrottle.THROTTLE_RATES = {**ScopedRateThrottle.THROTTLE_RATES, "export": "2/hour"}
    try:
        statuses = [admin_client.get(url(played, "csv")).status_code for _ in range(3)]
    finally:
        ScopedRateThrottle.THROTTLE_RATES["export"] = "10000/hour"
    assert statuses == [200, 200, 429]


def test_file_name_is_readable_from_the_frontend(settings):
    assert "Content-Disposition" in settings.CORS_EXPOSE_HEADERS
