from django.core.management.base import BaseCommand

from saas.services.billing import run_renewals
from saas.services.data import run_retention
from saas.views.school import run_monthly_challans


class Command(BaseCommand):
    help = 'Run renewals/expiry and retention. Idempotent — schedule hourly (cron or Windows Task Scheduler).'

    def handle(self, *args, **options):
        self.stdout.write(f'renewals: {run_renewals()}')
        self.stdout.write(f'retention: {run_retention()}')
        self.stdout.write(f'school challans: {run_monthly_challans()}')
