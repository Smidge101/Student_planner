"""Welcome page contact form."""

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings

from planner.models import BugReport

User = get_user_model()
JSON = 'application/json'
GOOD = {'name': 'Jordan Recruiter', 'email': 'Jordan@Example.com', 'message': 'Loved the demo! Are you open to internships?'}


@override_settings(REPORTS_EMAIL='owner@example.com')
class ContactTests(TestCase):
    def setUp(self):
        cache.clear()  # reset rate limits
        self.client = Client(enforce_csrf_checks=True)

    def send(self, data=None, csrf=True):
        token = {}
        if csrf:
            self.client.get('/api/auth/csrf/')
            token = {'HTTP_X_CSRFTOKEN': self.client.cookies['csrftoken'].value}
        return self.client.post('/api/contact/', data or GOOD, content_type=JSON, **token)

    def test_anyone_can_send_and_owner_can_reply(self):
        response = self.send()
        self.assertEqual(response.status_code, 201, response.content)
        report = BugReport.objects.get()
        self.assertEqual(report.kind, BugReport.Kind.CONTACT)
        self.assertEqual(report.contact_email, 'jordan@example.com')
        self.assertIsNone(report.user)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['owner@example.com'])
        self.assertEqual(message.reply_to, ['jordan@example.com'])
        self.assertIn('Jordan Recruiter', message.body)
        self.assertIn('internships', message.body)

    def test_logged_in_sender_is_linked(self):
        user = User.objects.create_user('ana', 'ana@example.com', 'pw-for-tests-123')
        self.client.force_login(user)
        self.send()
        self.assertEqual(BugReport.objects.get().user, user)

    def test_validation(self):
        bad = self.send({'name': ' ', 'email': 'not-an-email', 'message': 'hi'})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(set(bad.json()), {'name', 'email', 'message'})
        self.assertFalse(BugReport.objects.exists())

    def test_honeypot_pretends_success_but_keeps_nothing(self):
        response = self.send({**GOOD, 'website': 'http://spam.example'})
        self.assertEqual(response.status_code, 201)
        self.assertFalse(BugReport.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_needs_csrf_token(self):
        self.assertEqual(self.send(csrf=False).status_code, 403)

    def test_rate_limited(self):
        for _ in range(3):
            self.assertEqual(self.send().status_code, 201)
        self.assertEqual(self.send().status_code, 429)
        self.assertEqual(BugReport.objects.count(), 3)

    @override_settings(REPORTS_EMAIL='')
    def test_saved_even_without_email_setup(self):
        self.assertEqual(self.send().status_code, 201)
        self.assertEqual(BugReport.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_help_page_report_email_still_hides_student_email(self):
        user = User.objects.create_user('ana', 'ana@example.com', 'pw-for-tests-123')
        self.client.force_login(user)
        self.client.get('/api/auth/csrf/')
        self.client.post('/api/reports/', {'message': 'The calendar went blank'}, content_type=JSON,
                         HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
        message = mail.outbox[0]
        self.assertNotIn('ana@example.com', message.body)
        self.assertFalse(message.reply_to)
