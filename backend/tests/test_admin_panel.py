import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from pasanaku.models import ActivityLog, Contribution, Group, PushSubscription, ReminderLog, Round

from .conftest import PASSWORD, make_user

User = get_user_model()


@pytest.fixture
def root(db):
    return User.objects.create_superuser(username="root", email="root@example.com", password=PASSWORD)


@pytest.fixture
def panel(root):
    client = Client()
    client.force_login(root)
    return client


def test_the_panel_is_active_in_spanish_for_superusers(panel):
    response = panel.get("/admin/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "Pasanaku · administración" in html and "Panel de administración" in html
    for name in ("Grupos", "Rondas", "Aportes", "Suscripciones push", "Recordatorios enviados", "Registro de actividad", "Perfiles"):
        assert name in html


def test_ordinary_users_and_visitors_cannot_get_in(db, anon):
    user = make_user("normal")
    client = Client()
    client.force_login(user)
    assert client.get("/admin/").status_code == 302  # sent to the admin login
    assert Client().get("/admin/").status_code == 302


@pytest.mark.parametrize("model", ["group", "round", "contribution", "pushsubscription", "reminderlog", "activitylog"])
def test_every_list_page_opens(panel, active_group, model):
    assert panel.get(reverse(f"admin:pasanaku_{model}_changelist")).status_code == 200


def test_group_page_has_the_fee_and_reminder_settings(panel, active_group):
    response = panel.get(reverse("admin:pasanaku_group_change", args=[active_group["id"]]))
    html = response.content.decode()
    assert response.status_code == 200
    assert "Multas por retraso" in html and "Recordatorios" in html and "Tipo de multa por retraso" in html


def test_group_list_can_be_searched_and_filtered(panel, active_group):
    assert "Pasanaku de la oficina" in panel.get(reverse("admin:pasanaku_group_changelist") + "?q=oficina").content.decode()
    assert "Pasanaku de la oficina" not in panel.get(reverse("admin:pasanaku_group_changelist") + "?q=inexistente").content.decode()
    assert panel.get(reverse("admin:pasanaku_group_changelist") + "?status__exact=activo&late_fee_mode__exact=ninguna").status_code == 200


def action(panel, model, name, ids):
    return panel.post(reverse(f"admin:pasanaku_{model}_changelist"), {"action": name, "_selected_action": ids}, follow=True)


def test_action_marks_contributions_as_paid_but_never_in_closed_rounds(panel, active_group, root):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    ids = list(first.contributions.values_list("id", flat=True))
    assert "4 aportes marcados como pagados" in action(panel, "contribution", "mark_paid", ids).content.decode()
    assert not first.contributions.exclude(status="pagado").exists()
    assert ActivityLog.objects.filter(group_id=active_group["id"], detail__contains="panel de administración").count() == 4
    Round.objects.filter(pk=first.pk).update(status="cerrada")
    Contribution.objects.filter(round=first).update(status="pendiente")
    assert "0 aportes marcados" in action(panel, "contribution", "mark_paid", ids).content.decode()
    assert Contribution.objects.filter(round=first, status="pagado").count() == 0


def test_actions_collect_and_waive_fees(panel, active_group):
    first = Round.objects.get(group_id=active_group["id"], number=1)
    one, two, clean = list(first.contributions.all())[:3]
    Contribution.objects.filter(pk__in=[one.pk, two.pk]).update(late_fee=5, fee_status="pendiente")
    assert "1 multas marcadas como cobradas" in action(panel, "contribution", "collect_fees", [one.pk, clean.pk]).content.decode()
    assert "1 multas perdonadas" in action(panel, "contribution", "waive_fees", [two.pk, clean.pk]).content.decode()
    assert [Contribution.objects.get(pk=p).fee_status for p in (one.pk, two.pk, clean.pk)] == ["cobrada", "perdonada", "sin_multa"]


@pytest.mark.parametrize("model", ["group", "round", "contribution"])
def test_what_the_app_generates_cannot_be_added_by_hand(panel, active_group, model):
    assert panel.get(reverse(f"admin:pasanaku_{model}_add")).status_code == 403


def test_the_sections_are_named_in_spanish(panel):
    html = panel.get("/admin/").content.decode()
    assert ">Cuentas<" in html and ">Accounts<" not in html


def test_activity_log_is_read_only_evidence(panel, active_group):
    entry = ActivityLog.objects.filter(group_id=active_group["id"]).first()
    assert panel.get(reverse("admin:pasanaku_activitylog_add")).status_code == 403
    assert panel.post(reverse("admin:pasanaku_activitylog_change", args=[entry.pk]), {"detail": "cambiado"}).status_code == 403
    entry.refresh_from_db()
    assert entry.detail != "cambiado"


def test_push_test_action_explains_when_keys_are_missing(panel, users, settings):
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = ""
    sub = PushSubscription.objects.create(user=users[0], endpoint="https://push.example.com/x", p256dh="k", auth="a")
    assert "faltan las claves VAPID" in action(panel, "pushsubscription", "send_test", [sub.pk]).content.decode()


def test_subscriptions_cannot_be_added_by_hand_and_keys_are_not_editable(panel, users):
    assert panel.get(reverse("admin:pasanaku_pushsubscription_add")).status_code == 403
    sub = PushSubscription.objects.create(user=users[0], endpoint="https://push.example.com/x", p256dh="k", auth="a")
    page = panel.get(reverse("admin:pasanaku_pushsubscription_change", args=[sub.pk]))
    assert page.status_code == 200 and b'name="p256dh"' not in page.content


def test_profile_list_does_not_show_phone_numbers(panel, users):
    from accounts.models import Profile

    Profile.objects.create(user=users[0], phone="600123456")
    assert b"600123456" not in panel.get(reverse("admin:accounts_profile_changelist")).content


def test_admin_address_is_configurable(settings):
    assert settings.ADMIN_URL == "admin/"


def test_seed_can_create_the_panel_superuser(db):
    from django.core.management import call_command

    call_command("seed_demo_data", "--con-admin", password="Demo-Local-2026")
    root = User.objects.get(username="demo_root")
    assert root.is_superuser and root.is_staff and root.check_password("Demo-Local-2026")


def test_the_example_data_shows_fees(db):
    from django.core.management import call_command

    call_command("seed_demo_data", password="Demo-Local-2026")
    running = Group.objects.get(name="Pasanaku en marcha")
    assert running.late_fee_mode == "fija" and running.late_fee_grace_days == 1
    states = sorted(Contribution.objects.filter(round__group=running, round__number=2).values_list("status", "fee_status"))
    assert ("pagado", "pendiente") in states and ("retrasado", "pendiente") in states  # paid late and still late: both fined
    assert not Contribution.objects.filter(round__group=running, round__number=1).exclude(fee_status="sin_multa").exists()
