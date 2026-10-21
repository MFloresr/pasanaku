"""Sends today's contribution reminders as push notifications.

Run it once a day, after update_round_statuses, for example with cron:
  0 8 * * *  cd /path/backend && .venv/bin/python manage.py update_round_statuses && .venv/bin/python manage.py send_reminders
"""

from django.core.management.base import BaseCommand

from pasanaku.notifications import push_enabled
from pasanaku.reminders import send_due_reminders


class Command(BaseCommand):
    help = "Envía los recordatorios de aportes de hoy como notificaciones push al móvil."

    def handle(self, *args, **options):
        if not push_enabled():
            self.stdout.write(self.style.WARNING("Los recordatorios están desactivados: faltan VAPID_PUBLIC_KEY y VAPID_PRIVATE_KEY (usa generate_vapid_keys)."))
            return
        stats = send_due_reminders()
        self.stdout.write(self.style.SUCCESS(f"{stats['sent']} recordatorios enviados, {stats['no_phone']} sin móvil activado, {stats['skipped']} ya enviados hoy."))
