from django.core.management.base import BaseCommand

from planner.reminders import send_due_reminders


class Command(BaseCommand):
    help = 'Email due-date reminders. Schedule this every 15 minutes.'

    def handle(self, *args, **options):
        sent = send_due_reminders()
        self.stdout.write(f'Sent {sent} reminder email(s).')
