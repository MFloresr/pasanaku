import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from pasanaku.models import Contribution, Group, Round


def test_seed_demo_data_creates_the_example_groups(db, capsys):
    call_command("seed_demo_data", password="Demo-Local-2026")
    groups = {g.name: g for g in Group.objects.all()}
    draft, running = groups["Pasanaku de ejemplo (sin iniciar)"], groups["Pasanaku en marcha"]
    assert draft.status == "borrador" and draft.memberships.filter(is_active=True).count() == 4
    assert running.status == "activo" and running.rounds.count() == 4
    assert list(running.rounds.values_list("status", flat=True)) == ["cerrada", "en_curso", "pendiente", "pendiente"]
    states = set(Contribution.objects.filter(round__group=running).values_list("status", flat=True))
    assert states == {"pagado", "retrasado", "pendiente"}
    assert Round.objects.get(group=running, number=1).collector is not None
    assert "Demo-Local-2026" not in capsys.readouterr().out  # a given password is never echoed


def test_seed_demo_data_refuses_to_run_twice_unless_reset(db):
    call_command("seed_demo_data", password="Demo-Local-2026")
    with pytest.raises(CommandError):
        call_command("seed_demo_data", password="Demo-Local-2026")
    call_command("seed_demo_data", "--reset", password="Demo-Local-2026")
    assert Group.objects.count() == 2


def test_seed_generates_a_password_when_none_is_given(db, capsys, monkeypatch):
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)
    call_command("seed_demo_data")
    assert "Contraseña generada" in capsys.readouterr().out
