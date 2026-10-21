from datetime import timedelta
from io import StringIO

import pytest
from django.core import mail
from django.core.mail import EmailMultiAlternatives
from django.core.management import call_command
from django.utils import timezone

from pasanaku.mail_reminders import send_pasanaku_reminders
from pasanaku.models import EmailLog, Group, Notification, Round

DUE = timezone.localdate() + timedelta(days=10)


@pytest.fixture
def running(active_group, settings):
    """Running group whose round 1 is due on DUE."""
    settings.FRONTEND_URL = "https://pasanaku.example.com/"
    Round.objects.filter(group_id=active_group["id"], number=1).update(scheduled_date=DUE)
    return Group.objects.get(pk=active_group["id"])


def run(day):
    return send_pasanaku_reminders(day)


def test_a_payment_reminder_goes_to_everyone_who_still_owes(running, mailoutbox):
    stats = run(DUE - timedelta(days=2))
    payers = [m for m in mailoutbox if "vence en 2 días" in m.subject]
    assert len(payers) == 4 and stats["emails_sent"] == 5  # 4 payers + the beneficiary's turn notice
    message = payers[0]
    assert "Pasanaku de la oficina" in message.subject and message.to[0].endswith("@example.com")
    assert "50.00 EUR" in message.body and DUE.strftime("%d/%m/%Y") in message.body
    assert "https://pasanaku.example.com/groups/" in message.body and "//groups" not in message.body
    html, kind = message.alternatives[0]
    assert kind == "text/html" and "Abrir en Pasanaku" in html and "https://pasanaku.example.com/groups/" in html


def test_it_names_the_beneficiary_and_the_amount(running, mailoutbox):
    run(DUE - timedelta(days=2))
    beneficiary = Round.objects.get(group=running, number=1).beneficiary.user
    text = next(m.body for m in mailoutbox if "vence" in m.subject)
    assert f"Cobra esta ronda: {beneficiary.first_name or beneficiary.username}" in text


def test_running_twice_the_same_day_sends_nothing_more(running, mailoutbox):
    day = DUE - timedelta(days=2)
    run(day)
    count, notices = len(mailoutbox), Notification.objects.count()
    stats = run(day)
    assert len(mailoutbox) == count and Notification.objects.count() == notices
    assert stats["emails_sent"] == 0 and stats["emails_skipped"] == 5 and stats["notifications"] == 0
    assert EmailLog.objects.count() == 5


def test_a_new_day_sends_again_for_late_contributions(running, mailoutbox):
    run(DUE + timedelta(days=1))
    run(DUE + timedelta(days=2))
    late = [m for m in mailoutbox if m.subject.startswith("Aporte retrasado")]
    assert len(late) == 8
    assert "1 día de retraso" in late[0].body or "1 día" in late[0].body
    assert Notification.objects.filter(type="payment_late").count() == 8


def test_late_email_mentions_the_fee(running, mailoutbox):
    from pasanaku.models import Contribution

    Contribution.objects.filter(round__group=running, round__number=1).update(late_fee="5.00", fee_status="pendiente")
    run(DUE + timedelta(days=3))
    assert any("Multa acumulada: 5.00 EUR" in m.body for m in mailoutbox)


def test_paid_contributions_get_no_reminder(running, admin_client, mailoutbox):
    first = Round.objects.get(group=running, number=1)
    for c in first.contributions.all():
        admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json")
    mailoutbox.clear()
    run(DUE - timedelta(days=2))
    assert [m for m in mailoutbox if "vence" in m.subject] == []


def test_nothing_on_days_without_a_reminder(running, mailoutbox):
    stats = run(DUE - timedelta(days=5))
    assert stats["emails_sent"] == 1  # only the beneficiary's turn notice
    assert not [m for m in mailoutbox if "vence" in m.subject]


def test_the_beneficiary_gets_one_turn_email_ever(running, mailoutbox):
    run(DUE - timedelta(days=5))
    run(DUE - timedelta(days=4))
    turns = [m for m in mailoutbox if m.subject.startswith("Es tu turno de cobro")]
    beneficiary = Round.objects.get(group=running, number=1).beneficiary.user
    assert len(turns) == 1 and turns[0].to == [beneficiary.email]
    assert "Total previsto: 200.00 EUR" in turns[0].body


def test_groups_that_turned_reminders_off_are_skipped(running, mailoutbox):
    Group.objects.filter(pk=running.pk).update(reminders_enabled=False)
    assert run(DUE - timedelta(days=2))["emails_sent"] == 0 and mailoutbox == []


def test_draft_and_finished_groups_are_skipped(draft_group, mailoutbox, db):
    assert run(timezone.localdate())["emails_sent"] == 0


def test_people_without_an_email_are_counted_not_failed(running, users, mailoutbox):
    users[0].email = ""
    users[0].save()
    stats = run(DUE - timedelta(days=2))
    assert stats["no_email"] >= 1 and stats["failed"] == 0 and len(mailoutbox) < 9


def test_a_mail_server_failure_does_not_stop_the_run_and_is_retried(running, monkeypatch, mailoutbox):
    def boom(self, *a, **k):
        raise ConnectionError("smtp caído")

    monkeypatch.setattr(EmailMultiAlternatives, "send", boom)
    stats = run(DUE - timedelta(days=2))
    assert stats["failed"] == 5 and stats["emails_sent"] == 0 and EmailLog.objects.count() == 0  # nothing marked as sent
    monkeypatch.undo()
    assert run(DUE - timedelta(days=2))["emails_sent"] == 5


def test_it_never_closes_or_changes_rounds(running):
    before = list(Round.objects.filter(group=running).values_list("id", "status", "closed_at"))
    run(DUE + timedelta(days=3))
    assert list(Round.objects.filter(group=running).values_list("id", "status", "closed_at")) == before


def test_in_app_notices_are_created_and_not_repeated(running):
    run(DUE - timedelta(days=2))
    due = Notification.objects.filter(type="payment_due")
    assert due.count() == 4 and "vence en 2 días" in due.first().message
    run(DUE - timedelta(days=2))
    assert Notification.objects.filter(type="payment_due").count() == 4


def test_dry_run_changes_nothing(running, mailoutbox):
    stats = send_pasanaku_reminders(DUE - timedelta(days=2), dry_run=True)
    assert stats["would_send"] == 5 and mailoutbox == [] and EmailLog.objects.count() == 0


def test_the_command_runs_and_reports(running, mailoutbox):
    out = StringIO()
    call_command("send_pasanaku_reminders", stdout=out)
    assert "correos enviados" in out.getvalue()
    out = StringIO()
    call_command("send_pasanaku_reminders", "--dry-run", stdout=out)
    assert "Simulación" in out.getvalue()


def test_round_closed_email_goes_to_every_member_once(running, admin_client, django_capture_on_commit_callbacks):
    first = Round.objects.get(group=running, number=1)
    for c in first.contributions.all():
        admin_client.patch(f"/api/v1/contributions/{c.id}/", {"status": "pagado"}, format="json")
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        admin_client.post(f"/api/v1/rounds/{first.id}/close/")
    closed = [m for m in mail.outbox if m.subject.startswith("Ronda 1 cerrada")]
    assert len(closed) == 4 and "Ha cobrado" in closed[0].body and closed[0].alternatives


def test_names_with_html_are_escaped_in_html_but_not_in_text(running, users, mailoutbox):
    users[0].first_name = "Ana & <b>Co</b>"
    users[0].save()
    run(DUE - timedelta(days=2))
    message = next(m for m in mailoutbox if m.to == [users[0].email] and "vence" in m.subject)
    assert "Ana & <b>Co</b>" in message.body
    assert "&lt;b&gt;" in message.alternatives[0][0] and "<b>Co</b>" not in message.alternatives[0][0]


def test_a_group_name_with_line_breaks_cannot_inject_headers(running, mailoutbox):
    Group.objects.filter(pk=running.pk).update(name="Oficina\nBcc: otro@example.com")
    run(DUE - timedelta(days=2))
    assert all("\n" not in m.subject and not m.bcc for m in mailoutbox)


def test_in_production_without_smtp_nothing_is_marked_as_sent(running, settings, mailoutbox):
    settings.DEBUG = False
    settings.EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    stats = run(DUE - timedelta(days=2))
    assert stats["disabled"] == 5 and stats["emails_sent"] == 0 and EmailLog.objects.count() == 0
    assert Notification.objects.filter(type="payment_due").count() == 4  # the in-app notices still work
