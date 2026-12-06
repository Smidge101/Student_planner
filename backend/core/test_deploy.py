"""Production pieces: React fallback page, reminder URL, admin bootstrap, DB URL."""

import os
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from config.settings import _database_from_url
from planner.models import Assignment

User = get_user_model()


class FrontendFallbackTests(TestCase):
    def test_pages_get_index_html_but_api_does_not(self):
        with tempfile.TemporaryDirectory() as dist:
            Path(dist, 'index.html').write_text('<div id="root"></div>', encoding='utf-8')
            with override_settings(FRONTEND_DIST=Path(dist)):
                for page in ['/', '/dashboard', '/classes/3', '/reset-password']:
                    response = self.client.get(page)
                    self.assertEqual(response.status_code, 200, page)
                    self.assertIn(b'id="root"', b''.join(response.streaming_content))
                    self.assertEqual(response['Cache-Control'], 'no-cache')
                # Unknown API addresses stay real 404s instead of the app page.
                self.assertEqual(self.client.get('/api/nope/').status_code, 404)

    def test_helpful_message_when_not_built(self):
        with override_settings(FRONTEND_DIST=Path(tempfile.gettempdir()) / 'no-such-dist'):
            response = self.client.get('/dashboard')
        self.assertEqual(response.status_code, 404)
        self.assertIn(b'localhost:5173', response.content)


class CronReminderTests(TestCase):
    URL = '/api/cron/send-reminders/'

    def setUp(self):
        user = User.objects.create_user('ana', 'ana@example.com', 'pw-for-tests-123')
        user.profile.email_verified = True
        user.profile.save()
        Assignment.objects.create(user=user, title='Essay', due_at=timezone.now() + timedelta(hours=2))

    @override_settings(CRON_SECRET='s3cret-value')
    def test_right_secret_sends(self):
        response = self.client.post(self.URL, HTTP_AUTHORIZATION='Bearer s3cret-value')
        self.assertEqual(response.json(), {'sent': 1, 'demo_accounts_removed': 0})
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(CRON_SECRET='s3cret-value')
    def test_wrong_or_missing_secret_looks_like_nothing_is_there(self):
        self.assertEqual(self.client.post(self.URL, HTTP_AUTHORIZATION='Bearer wrong').status_code, 404)
        self.assertEqual(self.client.post(self.URL).status_code, 404)
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(CRON_SECRET='')
    def test_off_when_no_secret_configured(self):
        self.assertEqual(self.client.post(self.URL, HTTP_AUTHORIZATION='Bearer ').status_code, 404)


class EnsureAdminTests(TestCase):
    ENV = {
        'DJANGO_SUPERUSER_USERNAME': 'owner',
        'DJANGO_SUPERUSER_EMAIL': 'owner@example.com',
        'DJANGO_SUPERUSER_PASSWORD': 'a-strong-owner-pass-1',
    }

    def run_command(self):
        out = StringIO()
        call_command('ensure_admin', stdout=out)
        return out.getvalue()

    def test_creates_once_and_never_changes_password(self):
        with mock.patch.dict(os.environ, self.ENV):
            self.assertIn('created', self.run_command())
        owner = User.objects.get(username='owner')
        self.assertTrue(owner.is_superuser)
        self.assertTrue(owner.profile.email_verified)
        with mock.patch.dict(os.environ, {**self.ENV, 'DJANGO_SUPERUSER_PASSWORD': 'different-pass-22'}):
            self.assertIn('already exists', self.run_command())
        owner.refresh_from_db()
        self.assertTrue(owner.check_password('a-strong-owner-pass-1'))

    def test_skips_without_variables(self):
        with mock.patch.dict(os.environ, {'DJANGO_SUPERUSER_PASSWORD': ''}):
            self.assertIn('skipping', self.run_command())
        self.assertFalse(User.objects.filter(is_superuser=True).exists())


class DatabaseUrlTests(TestCase):
    def test_render_style_url(self):
        db = _database_from_url('postgresql://swp_user:p%40ss@dpg-abc123-a:5432/studywebplanner')
        self.assertEqual(db['NAME'], 'studywebplanner')
        self.assertEqual(db['USER'], 'swp_user')
        self.assertEqual(db['PASSWORD'], 'p@ss')
        self.assertEqual(db['HOST'], 'dpg-abc123-a')
        self.assertEqual(db['PORT'], '5432')

    def test_default_port(self):
        self.assertEqual(_database_from_url('postgres://u:p@host/db')['PORT'], '5432')
