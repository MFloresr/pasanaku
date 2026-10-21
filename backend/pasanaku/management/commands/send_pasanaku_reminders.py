"""Sends the e-mail reminders and creates the in-app notices for today.

Run it once a day, for example with cron (after update_round_statuses):
  0 8 * * *  cd /path/backend && .venv/bin/python manage.py update_round_statuses && .venv/bin/python manage.py send_pasanaku_reminders

It is safe to run several times a day: nothing is sent twice. The same command works in a GitHub Actions
scheduled workflow or in the scheduler of Railway/Render. It never closes rounds.
"""

from django.core.management.base import BaseCommand

from pasanaku.mail_reminders import send_pasanaku_reminders


class Command(BaseCommand):
    help = "Envía los recordatorios por correo y crea los avisos de la app (sin repetir ninguno)."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Solo cuenta lo que se enviaría, sin enviar ni guardar nada.")

    def handle(self, *args, dry_run=False, **options):
        stats = send_pasanaku_reminders(dry_run=dry_run)
        if dry_run:
            self.stdout.write(self.style.WARNING(f"Simulación: se enviarían {stats['would_send']} avisos."))
            return
        if stats["disabled"]:
            self.stdout.write(self.style.WARNING("Los correos están desactivados: falta EMAIL_HOST (SMTP). Los avisos de la app sí se han creado."))
        self.stdout.write(
            self.style.SUCCESS(
                f"{stats['emails_sent']} correos enviados, {stats['notifications']} avisos nuevos en la app, "
                f"{stats['emails_skipped']} ya enviados, {stats['no_email']} personas sin correo, {stats['failed']} fallos."
            )
        )
