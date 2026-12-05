import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """Creates the site owner's admin account from environment variables.

    Render's free plan has no shell for `createsuperuser`, so the build runs
    this instead. It does nothing if the variables are missing or the account
    already exists (it never changes an existing password).
    """

    help = 'Create the admin account from DJANGO_SUPERUSER_USERNAME/EMAIL/PASSWORD if missing.'

    def handle(self, *args, **options):
        username = os.environ.get('DJANGO_SUPERUSER_USERNAME', '').strip()
        email = os.environ.get('DJANGO_SUPERUSER_EMAIL', '').strip()
        password = os.environ.get('DJANGO_SUPERUSER_PASSWORD', '')
        if not (username and email and password):
            self.stdout.write('ensure_admin: variables not set, skipping.')
            return
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f'ensure_admin: "{username}" already exists.')
            return
        user = User.objects.create_superuser(username=username, email=email, password=password)
        user.profile.email_verified = True
        user.profile.save(update_fields=['email_verified'])
        self.stdout.write(f'ensure_admin: created admin "{username}".')
