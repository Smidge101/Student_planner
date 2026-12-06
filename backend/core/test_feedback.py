"""Demo test-drive tooling: email failures, demo counter, demo feedback."""

import smtplib
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core import demo
from planner.models import BugReport, DemoVisit

User = get_user_model()
JSON = 'application/json'
PASSWORD = 'pastel-planner-42'

# What Resend does without a verified domain: refuse anyone but the owner.
REFUSED = smtplib.SMTPRecipientsRefused({'student@example.com': (550, b'testing emails only to owner')})


class Base(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(enforce_csrf_checks=True)

    def post(self, url, data=None):
        self.client.get('/api/auth/csrf/')
        return self.client.post(url, data or {}, content_type=JSON,
                                HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)


@mock.patch('core.emails._send', side_effect=REFUSED)
class EmailFailureTests(Base):
    def test_signup_still_works_when_email_is_refused(self, _send):
        response = self.post('/api/auth/signup/', {
            'full_name': 'Sam Student', 'email': 'student@example.com', 'username': 'sam',
            'password': PASSWORD, 'password_confirm': PASSWORD,
        })
        self.assertEqual(response.status_code, 201, response.content)
        self.assertFalse(response.json()['profile']['email_verified'])
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)  # logged in

    def test_password_reset_answers_normally(self, _send):
        User.objects.create_user('sam', 'student@example.com', PASSWORD)
        response = self.post('/api/auth/password-reset/', {'email': 'student@example.com'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('If an account uses that email', response.json()['detail'])

    def test_resend_link_says_it_could_not_send(self, _send):
        self.client.force_login(User.objects.create_user('sam', 'student@example.com', PASSWORD))
        response = self.post('/api/auth/resend-verification/')
        self.assertEqual(response.status_code, 503)
        self.assertIn("couldn't send", response.json()['detail'])

    def test_change_email_still_saves(self, _send):
        self.client.force_login(User.objects.create_user('sam', 'student@example.com', PASSWORD))
        response = self.post('/api/auth/change-email/', {'email': 'new@example.com', 'current_password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['email'], 'new@example.com')


class DemoCounterTests(Base):
    def test_every_demo_is_counted_and_count_survives_cleanup(self):
        for _ in range(3):
            self.client = Client(enforce_csrf_checks=True)
            self.assertEqual(self.post('/api/auth/demo/').status_code, 201)
        self.assertEqual(DemoVisit.objects.count(), 3)
        User.objects.filter(profile__is_demo=True).update(date_joined=timezone.now() - timedelta(days=2))
        demo.delete_expired_demo_accounts()
        self.assertFalse(User.objects.filter(profile__is_demo=True).exists())
        self.assertEqual(DemoVisit.objects.count(), 3)

    def test_admin_shows_the_total(self):
        demo.create_demo_user()
        demo.create_demo_user()
        owner = User.objects.create_superuser('owner', 'owner@example.com', PASSWORD)
        self.client.force_login(owner)
        page = self.client.get('/admin/planner/demovisit/').content.decode()
        self.assertIn('Demos started: 2 total', page)


@override_settings(REPORTS_EMAIL='owner@example.com')
class DemoFeedbackTests(Base):
    def start_demo(self):
        return self.post('/api/auth/demo/').json()

    def test_demo_visitor_can_answer_would_you_use_this(self):
        me = self.start_demo()
        response = self.post('/api/feedback/', {'would_use': 'yes', 'comment': 'Love the calendar!'})
        self.assertEqual(response.status_code, 201, response.content)
        report = BugReport.objects.get(kind=BugReport.Kind.FEEDBACK)
        self.assertEqual(report.would_use, 'yes')
        self.assertEqual(report.message, 'Love the calendar!')
        self.assertEqual(report.user_id, me['id'])
        self.assertEqual(mail.outbox[-1].to, ['owner@example.com'])
        self.assertIn("Yes, I'd use it", mail.outbox[-1].subject)

    def test_feedback_stays_after_the_demo_is_deleted(self):
        me = self.start_demo()
        self.post('/api/feedback/', {'would_use': 'maybe'})
        User.objects.filter(pk=me['id']).delete()
        report = BugReport.objects.get(kind=BugReport.Kind.FEEDBACK)
        self.assertIsNone(report.user)
        self.assertEqual(report.would_use, 'maybe')

    def test_comment_is_optional_and_answer_is_checked(self):
        self.start_demo()
        self.assertEqual(self.post('/api/feedback/', {'would_use': 'no'}).status_code, 201)
        self.assertEqual(self.post('/api/feedback/', {'would_use': 'definitely'}).status_code, 400)

    def test_needs_a_logged_in_visitor(self):
        self.assertEqual(self.post('/api/feedback/', {'would_use': 'yes'}).status_code, 403)
