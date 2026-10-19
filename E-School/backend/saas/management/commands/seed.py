import os

from django.conf import settings
from django.core.management.base import BaseCommand

from saas.seed import seed


class Command(BaseCommand):
    help = 'Seed the plan catalogue, draft policies, integrations, holidays and a platform-admin staff account (first run only).'

    def handle(self, *args, **options):
        created = seed(os.environ.get('SEED_STAFF_EMAIL'), os.environ.get('SEED_STAFF_PASSWORD'))
        if not created:
            self.stdout.write('Already seeded - nothing to do.')
            return
        self.stdout.write(self.style.SUCCESS('Seeded catalogue, draft policies and a staff account:'))
        self.stdout.write(f"  Staff console: {settings.NOVU['APP_URL']}/console")
        self.stdout.write(f"  Email:    {created['email']}")
        self.stdout.write(f"  Password: {created['password']}   (shown once - create your own staff user and disable this one)")
