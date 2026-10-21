"""Marks pending contributions as late once their round date has passed.

Run it daily, for example with cron:  0 6 * * *  cd /path/backend && .venv/bin/python manage.py update_round_statuses
It never closes a round: only the admin does that.
"""

from django.core.management.base import BaseCommand

from pasanaku.services import mark_late_contributions


class Command(BaseCommand):
    help = "Marca como «retrasado» los aportes pendientes cuya fecha de ronda ya pasó."

    def handle(self, *args, **options):
        updated = mark_late_contributions()
        self.stdout.write(self.style.SUCCESS(f"{updated} aportes marcados como retrasados."))
