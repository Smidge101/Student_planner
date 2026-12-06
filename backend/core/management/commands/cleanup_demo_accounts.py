from django.core.management.base import BaseCommand

from core.demo import delete_expired_demo_accounts


class Command(BaseCommand):
    help = 'Delete demo accounts older than 24 hours (the reminder job also does this).'

    def handle(self, *args, **options):
        self.stdout.write(f'Removed {delete_expired_demo_accounts()} demo account(s).')
