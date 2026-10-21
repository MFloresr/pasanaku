"""Demo data: users, a draft group and a running group with rounds and contributions in several states.

Passwords are never stored in the code: pass --password, set DEMO_PASSWORD, or let the command generate
one and print it once. The accounts are only meant for local development.
"""

import os
import secrets
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile
from pasanaku import services
from pasanaku.models import Contribution, Group, Membership

User = get_user_model()

USERS = [
    ("demo_admin", "Ana (admin)"),
    ("demo_luis", "Luis"),
    ("demo_marta", "Marta"),
    ("demo_pedro", "Pedro"),  # the fourth participant of the example groups
]


class Command(BaseCommand):
    help = "Crea datos de ejemplo: 1 admin, 3 usuarios, 1 grupo en borrador con 4 participantes y 1 grupo iniciado con rondas y aportes."

    def add_arguments(self, parser):
        parser.add_argument("--password", help="Contraseña de las cuentas de ejemplo (por defecto DEMO_PASSWORD o una aleatoria)")
        parser.add_argument("--reset", action="store_true", help="Borra antes los datos de ejemplo")
        parser.add_argument("--con-admin", action="store_true", help="Crea también el superusuario demo_root para entrar en el panel de administración (solo desarrollo)")

    @transaction.atomic
    def handle(self, *args, password=None, reset=False, con_admin=False, **options):
        usernames = [u for u, _ in USERS] + ["demo_root"]
        if reset:
            Group.objects.filter(admin__username__in=usernames).delete()
            User.objects.filter(username__in=usernames).delete()
        elif User.objects.filter(username__in=usernames).exists():
            raise CommandError("Ya existen datos de ejemplo. Usa --reset para recrearlos.")

        generated = not (password or os.environ.get("DEMO_PASSWORD"))
        password = password or os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(12)
        users = {}
        for username, first_name in USERS:
            user = User.objects.create_user(username=username, email=f"{username}@example.com", password=password, first_name=first_name)
            Profile.objects.create(user=user)
            users[username] = user
        admin, others = users["demo_admin"], [users[u] for u, _ in USERS[1:]]
        if con_admin:
            root = User.objects.create_superuser(username="demo_root", email="demo_root@example.com", password=password, first_name="Panel")
            Profile.objects.create(user=root)
        today = timezone.localdate()

        # 1. Draft group with the four participants, ready to be started
        draft = services.create_group(
            admin,
            {"name": "Pasanaku de ejemplo (sin iniciar)", "description": "Listo para iniciar: elige el orden y empieza.", "amount": Decimal("25.00"),
             "currency": "EUR", "frequency": Group.Frequency.MONTHLY, "start_date": today + timedelta(days=14), "max_participants": 4},
        )
        for user in others:
            services.join_group(user, draft.invite_code)

        # 2. Running group: round 1 closed, round 2 in progress with contributions in each state
        running = services.create_group(
            admin,
            {"name": "Pasanaku en marcha", "description": "Ronda 1 cerrada y ronda 2 en curso.", "amount": Decimal("50.00"), "currency": "EUR",
             "frequency": Group.Frequency.WEEKLY, "start_date": today - timedelta(days=10), "max_participants": 4, "allows_self_payment": True,
             "reminders_enabled": True, "reminder_days_before": 2},
        )
        for user in others:
            services.join_group(user, running.invite_code)
        members = list(Membership.objects.filter(group=running).order_by("joined_at"))
        services.set_order(running, admin, [m.pk for m in members])
        services.start_group(running, admin, order_mode="manual")

        first, second = running.rounds.get(number=1), running.rounds.get(number=2)
        for contribution in first.contributions.all():
            services.update_contribution(contribution, admin, Contribution.Status.PAID)
        services.close_round(first, admin)
        # Late-fee rules of the example group (set now so the pretend payments of round 1 above are not fined)
        Group.objects.filter(pk=running.pk).update(late_fee_mode=Group.LateFeeMode.FIXED, late_fee_value=Decimal("5.00"), late_fee_grace_days=1)
        second.refresh_from_db()  # closing round 1 opened round 2
        paid, late, *_ = second.contributions.all()
        services.update_contribution(paid, admin, Contribution.Status.PAID)
        services.update_contribution(late, admin, Contribution.Status.LATE)
        services.assess_late_fees()  # what the daily job does: the overdue ones get their fee

        self.stdout.write(self.style.SUCCESS("Datos de ejemplo creados."))
        self.stdout.write(f"Usuarios: {', '.join(u for u, _ in USERS)}  (el administrador es demo_admin)")
        if con_admin:
            self.stdout.write("Panel de administración: usuario demo_root (misma contraseña)")
        if generated:
            self.stdout.write(f"Contraseña generada (cópiala ahora, no se vuelve a mostrar): {password}")
        self.stdout.write(f"Código del grupo sin iniciar: {draft.invite_code}")
