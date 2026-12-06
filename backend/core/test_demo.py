"""'Try the demo' accounts."""

from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core import demo
from planner.models import Assignment, CalendarEvent, Course, UserAchievement
from planner.reminders import send_due_reminders

User = get_user_model()
JSON = 'application/json'


class DemoTest(TestCase):
    def setUp(self):
        cache.clear()  # reset rate limits
        self.client = Client(enforce_csrf_checks=True)

    def csrf(self):
        self.client.get('/api/auth/csrf/')
        return self.client.cookies['csrftoken'].value

    def post(self, url, data=None):
        return self.client.post(url, data or {}, content_type=JSON, HTTP_X_CSRFTOKEN=self.csrf())

    def start(self, tz='America/Chicago'):
        response = self.post('/api/auth/demo/', {'timezone': tz})
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()


class StartDemoTests(DemoTest):
    def test_one_click_logs_into_a_filled_demo(self):
        me = self.start()
        self.assertTrue(me['profile']['is_demo'])
        self.assertEqual(me['display_name'], 'Alex')
        self.assertEqual(me['profile']['timezone'], 'America/Chicago')
        self.assertGreaterEqual(me['level'], 2)

        dashboard = self.client.get('/api/dashboard/').json()
        self.assertTrue(dashboard['upcoming_tasks'])
        self.assertTrue(dashboard['upcoming_events'])
        self.assertTrue(dashboard['achievements'])
        self.assertEqual(len(self.client.get('/api/courses/').json()), 4)
        # One badge pops up as "Achievement unlocked" on arrival.
        self.assertEqual([a['slug'] for a in self.client.get('/api/achievements/unseen/').json()], ['baby-steps'])

    def test_every_visitor_gets_their_own_account(self):
        first = self.start()
        self.client = Client(enforce_csrf_checks=True)
        second = self.start()
        self.assertNotEqual(first['id'], second['id'])
        self.assertEqual(Course.objects.filter(user_id=first['id']).count(), 4)
        self.assertEqual(Course.objects.filter(user_id=second['id']).count(), 4)

    def test_bad_time_zone_falls_back_to_utc(self):
        self.assertEqual(self.start(tz='Mars/Olympus')['profile']['timezone'], 'UTC')

    def test_needs_csrf_and_is_rate_limited(self):
        refused = self.client.post('/api/auth/demo/', {}, content_type=JSON)
        self.assertEqual(refused.status_code, 403)
        cache.clear()  # refused attempts count toward the limit too; start fresh
        for _ in range(10):
            self.client = Client(enforce_csrf_checks=True)
            self.start()
        self.client = Client(enforce_csrf_checks=True)
        self.assertEqual(self.post('/api/auth/demo/').status_code, 429)

    def test_demo_cannot_log_in_with_a_password(self):
        me = self.start()
        user = User.objects.get(pk=me['id'])
        self.assertFalse(user.has_usable_password())


class DemoLockDownTests(DemoTest):
    def test_cannot_change_email_or_password_or_get_mail(self):
        self.start()
        email = self.post('/api/auth/change-email/', {'email': 'victim@example.com', 'current_password': 'x'})
        self.assertEqual(email.status_code, 403)
        self.assertIn('Demo accounts', email.json()['detail'])
        self.assertEqual(self.post('/api/auth/change-password/', {}).status_code, 403)
        self.assertEqual(self.post('/api/auth/resend-verification/').status_code, 403)
        self.assertEqual(len(mail.outbox), 0)

    def test_demo_never_gets_reminder_emails(self):
        me = self.start()
        user = User.objects.get(pk=me['id'])
        # Even with reminders switched on and something due right away.
        user.profile.email_reminders = True
        user.profile.event_reminders = True
        user.profile.save()
        Assignment.objects.create(user=user, title='Due soon', due_at=timezone.now() + timedelta(minutes=30))
        self.assertEqual(send_due_reminders(), 0)

    def test_demo_can_use_the_planner(self):
        me = self.start()
        task = Assignment.objects.filter(user_id=me['id'], completed_at__isnull=True).first()
        response = self.post(f'/api/assignments/{task.pk}/complete/')
        self.assertGreater(response.json()['xp_change'], 0)


class DemoCleanupTests(DemoTest):
    def test_expired_demos_are_deleted_with_their_data(self):
        old = self.start()
        self.client = Client(enforce_csrf_checks=True)
        fresh = self.start()
        User.objects.filter(pk=old['id']).update(date_joined=timezone.now() - timedelta(hours=25))
        real = User.objects.create_user('real', 'real@example.com', 'pw-for-tests-123')
        User.objects.filter(pk=real.pk).update(date_joined=timezone.now() - timedelta(days=30))

        self.assertEqual(demo.delete_expired_demo_accounts(), 1)
        self.assertFalse(User.objects.filter(pk=old['id']).exists())
        self.assertFalse(CalendarEvent.objects.filter(user_id=old['id']).exists())
        self.assertFalse(UserAchievement.objects.filter(user_id=old['id']).exists())
        self.assertTrue(User.objects.filter(pk=fresh['id']).exists())
        self.assertTrue(User.objects.filter(pk=real.pk).exists())  # real accounts are never touched

    @override_settings(CRON_SECRET='s3cret')
    def test_cron_job_also_cleans_up(self):
        me = self.start()
        User.objects.filter(pk=me['id']).update(date_joined=timezone.now() - timedelta(days=2))
        response = Client().post('/api/cron/send-reminders/', HTTP_AUTHORIZATION='Bearer s3cret')
        self.assertEqual(response.json()['demo_accounts_removed'], 1)

    def test_cap_removes_oldest_demos_first(self):
        with mock.patch.object(demo, 'MAX_DEMO_ACCOUNTS', 2):
            ids = [demo.create_demo_user().pk for _ in range(3)]
        self.assertFalse(User.objects.filter(pk=ids[0]).exists())
        self.assertTrue(User.objects.filter(pk__in=ids[1:]).count() == 2)
