from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from pasanaku import notifications, reminders
from pasanaku.models import Contribution, Group, PushSubscription, ReminderLog, Round

from .conftest import client_for

DUE = timezone.localdate() + timedelta(days=10)


@pytest.fixture(autouse=True)
def push_config(settings):
    settings.VAPID_PUBLIC_KEY = "BPUBLICKEYOFTHESERVER"
    settings.VAPID_PRIVATE_KEY = "privatekeyoftheserver"
    settings.VAPID_CLAIM_EMAIL = "mailto:admin@example.com"


@pytest.fixture
def sent(monkeypatch):
    calls = []
    monkeypatch.setattr(notifications, "webpush", lambda **kw: calls.append(kw))
    return calls


@pytest.fixture
def running(active_group):
    """Running group whose round 1 is due on DUE; returns the Group."""
    Round.objects.filter(group_id=active_group["id"], number=1).update(scheduled_date=DUE)
    return Group.objects.get(pk=active_group["id"])


def phone(user, n=1):
    PushSubscription.objects.create(user=user, endpoint=f"https://push.example.com/{user.username}/{n}", p256dh="k", auth="a")


def titles(sent):
    import json

    return [json.loads(c["data"]) for c in sent]


def test_a_reminder_goes_out_days_before_the_due_date(running, users, sent):
    phone(users[0])
    stats = reminders.send_due_reminders(DUE - timedelta(days=2))
    assert stats == {"sent": 1, "no_phone": 3, "skipped": 0}
    message = titles(sent)[0]
    assert "vence en 2 días" in message["body"] and "Pasanaku de la oficina" in message["body"] and "50.00 EUR" in message["body"]
    assert message["url"] == f"/groups/{running.id}"
    assert ReminderLog.objects.get().kind == "previo"


def test_nothing_goes_out_on_other_days(running, users, sent):
    phone(users[0])
    for days in (-9, -5, -1):
        assert reminders.send_due_reminders(DUE + timedelta(days=days))["sent"] == 0
    assert sent == []


def test_the_same_reminder_is_not_sent_twice_in_a_day(running, users, sent):
    phone(users[0])
    reminders.send_due_reminders(DUE - timedelta(days=2))
    again = reminders.send_due_reminders(DUE - timedelta(days=2))
    assert again["sent"] == 0 and again["skipped"] == 1 and len(sent) == 1


def test_a_reminder_on_the_due_day(running, users, sent):
    phone(users[0])
    reminders.send_due_reminders(DUE)
    assert titles(sent)[0]["title"] == "Hoy vence tu aporte"
    assert ReminderLog.objects.get().kind == "dia"


def test_days_before_zero_only_reminds_on_the_day(running, users, sent):
    Group.objects.filter(pk=running.pk).update(reminder_days_before=0)
    phone(users[0])
    assert reminders.send_due_reminders(DUE - timedelta(days=2))["sent"] == 0
    assert reminders.send_due_reminders(DUE)["sent"] == 1


def test_each_group_sets_its_own_days(running, users, sent):
    Group.objects.filter(pk=running.pk).update(reminder_days_before=5)
    phone(users[0])
    assert reminders.send_due_reminders(DUE - timedelta(days=2))["sent"] == 0
    assert reminders.send_due_reminders(DUE - timedelta(days=5))["sent"] == 1


def test_late_reminders_mention_the_days_and_the_fee(running, users, sent):
    Group.objects.filter(pk=running.pk).update(late_fee_mode="fija", late_fee_value=5)
    phone(users[0])
    today = DUE + timedelta(days=3)
    from pasanaku import services

    services.assess_late_fees(today)
    reminders.send_due_reminders(today)
    message = titles(sent)[0]
    assert message["title"] == "Aporte retrasado"
    assert "3 días de retraso" in message["body"] and "Multa acumulada: 5.00 EUR" in message["body"]


def test_late_reminders_stop_after_a_week(running, users, sent):
    phone(users[0])
    assert reminders.send_due_reminders(DUE + timedelta(days=7))["sent"] == 1
    assert reminders.send_due_reminders(DUE + timedelta(days=8))["sent"] == 0


def test_a_paid_contribution_gets_no_reminder(running, users, admin_client, sent):
    phone(users[0])
    mine = Contribution.objects.get(round__group=running, round__number=1, membership__user=users[0])
    admin_client.patch(f"/api/v1/contributions/{mine.id}/", {"status": "pagado"}, format="json")
    assert reminders.send_due_reminders(DUE - timedelta(days=2))["sent"] == 0


def test_groups_with_reminders_off_or_not_running_are_skipped(running, users, sent):
    phone(users[0])
    Group.objects.filter(pk=running.pk).update(reminders_enabled=False)
    assert reminders.send_due_reminders(DUE - timedelta(days=2))["sent"] == 0
    Group.objects.filter(pk=running.pk).update(reminders_enabled=True, status="cancelado")
    assert reminders.send_due_reminders(DUE - timedelta(days=2))["sent"] == 0


def test_without_a_phone_it_is_not_recorded_so_it_can_still_arrive(running, users, sent):
    day = DUE - timedelta(days=2)
    assert reminders.send_due_reminders(day) == {"sent": 0, "no_phone": 4, "skipped": 0}
    assert ReminderLog.objects.count() == 0
    phone(users[0])  # turns notifications on later the same day
    assert reminders.send_due_reminders(day)["sent"] == 1


def test_every_phone_of_the_person_gets_it(running, users, sent):
    phone(users[0], 1), phone(users[0], 2)
    assert reminders.send_due_reminders(DUE)["sent"] == 1
    assert len(sent) == 2


def test_the_command_reports_what_it_did(running, users, sent, capsys):
    phone(users[0])
    from django.core.management import call_command as run
    import pasanaku.reminders as module

    original = module.timezone.localdate
    module.timezone.localdate = lambda: DUE
    try:
        run("send_reminders")
    finally:
        module.timezone.localdate = original
    assert "1 recordatorios enviados" in capsys.readouterr().out


def test_the_command_warns_when_push_is_not_configured(settings, capsys):
    settings.VAPID_PUBLIC_KEY = settings.VAPID_PRIVATE_KEY = ""
    call_command("send_reminders")
    assert "faltan VAPID_PUBLIC_KEY" in capsys.readouterr().out


def test_members_see_and_the_admin_changes_the_reminder_settings(running, admin_client, users):
    url = f"/api/v1/groups/{running.id}/"
    assert client_for(users[0]).get(url).json()["reminder_days_before"] == 2
    assert client_for(users[0]).patch(url, {"reminders_enabled": False}, format="json").status_code == 403
    assert admin_client.patch(url, {"reminders_enabled": False}, format="json").json()["reminders_enabled"] is False
