"""Email features: verification, password reset, reminders, report alerts."""

import re
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone

from planner.models import Assignment, CalendarEvent, Course, EventReminderLog, ReminderLog
from planner.reminders import send_due_reminders

User = get_user_model()
JSON = 'application/json'
PASSWORD = 'pastel-planner-42'


def link_params(message):
    """The query parameters of the first link in an email's plain text."""
    url = re.search(r'https?://\S+', message.body).group(0)
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


class EmailTest(TestCase):
    def setUp(self):
        cache.clear()

    def post(self, url, data=None):
        return self.client.post(url, data or {}, content_type=JSON)

    def make_user(self, name='ana', verified=True, **profile):
        user = User.objects.create_user(name, f'{name}@example.com', PASSWORD, full_name=name.title())
        user.profile.email_verified = verified
        for key, value in profile.items():
            setattr(user.profile, key, value)
        user.profile.save()
        return user


class VerificationTests(EmailTest):
    def signup(self):
        return self.post('/api/auth/signup/', {
            'full_name': 'Ana Lopez', 'email': 'ana@example.com', 'username': 'ana',
            'password': PASSWORD, 'password_confirm': PASSWORD,
        })

    def test_signup_sends_link_that_confirms_email(self):
        self.assertFalse(self.signup().json()['profile']['email_verified'])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ana@example.com'])
        self.assertIn('/verify-email?token=', mail.outbox[0].body)

        self.client.logout()  # the link works without being logged in
        response = self.post('/api/auth/verify-email/', {'token': link_params(mail.outbox[0])['token']})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.get(username='ana').profile.email_verified)

    def test_tampered_token_rejected(self):
        self.signup()
        token = link_params(mail.outbox[0])['token']
        self.assertEqual(self.post('/api/auth/verify-email/', {'token': token[:-2] + 'xx'}).status_code, 400)
        self.assertEqual(self.post('/api/auth/verify-email/', {'token': ''}).status_code, 400)

    def test_changing_email_unverifies_and_old_link_stops_working(self):
        self.signup()
        old_token = link_params(mail.outbox[0])['token']
        response = self.post('/api/auth/change-email/', {'email': 'new@example.com', 'current_password': PASSWORD})
        self.assertFalse(response.json()['profile']['email_verified'])
        self.assertEqual(mail.outbox[-1].to, ['new@example.com'])
        # The link sent to the old address can't confirm the new one.
        self.assertEqual(self.post('/api/auth/verify-email/', {'token': old_token}).status_code, 400)
        new_token = link_params(mail.outbox[-1])['token']
        self.assertEqual(self.post('/api/auth/verify-email/', {'token': new_token}).status_code, 200)

    def test_resend_verification(self):
        user = self.make_user(verified=False)
        self.client.force_login(user)
        self.assertEqual(self.post('/api/auth/resend-verification/').status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        user.profile.email_verified = True
        user.profile.save()
        self.post('/api/auth/resend-verification/')
        self.assertEqual(len(mail.outbox), 1)  # nothing sent once confirmed


class PasswordResetTests(EmailTest):
    def test_full_reset_flow(self):
        user = self.make_user(verified=False)
        response = self.post('/api/auth/password-reset/', {'email': 'ANA@example.com'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        params = link_params(mail.outbox[0])

        confirm = {'uid': params['uid'], 'token': params['token'],
                   'new_password': 'lavender-skies-77', 'new_password_confirm': 'lavender-skies-77'}
        self.assertEqual(self.post('/api/auth/password-reset/confirm/', confirm).status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password('lavender-skies-77'))
        self.assertTrue(user.profile.email_verified)  # they proved they own the inbox
        # Links are single-use.
        reused = self.post('/api/auth/password-reset/confirm/', confirm)
        self.assertEqual(reused.status_code, 400)
        self.assertIn('invalid or has expired', reused.json()['non_field_errors'][0])

    def test_unknown_email_gets_same_answer_and_no_mail(self):
        self.make_user()
        known = self.post('/api/auth/password-reset/', {'email': 'ana@example.com'}).json()
        unknown = self.post('/api/auth/password-reset/', {'email': 'nobody@example.com'}).json()
        self.assertEqual(known, unknown)
        self.assertEqual(len(mail.outbox), 1)

    def test_bad_token_and_weak_password(self):
        self.make_user()
        self.post('/api/auth/password-reset/', {'email': 'ana@example.com'})
        params = link_params(mail.outbox[0])
        bad = self.post('/api/auth/password-reset/confirm/', {
            'uid': params['uid'], 'token': 'nope', 'new_password': 'lavender-skies-77', 'new_password_confirm': 'lavender-skies-77',
        })
        self.assertEqual(bad.status_code, 400)
        weak = self.post('/api/auth/password-reset/confirm/', {
            'uid': params['uid'], 'token': params['token'], 'new_password': '12345678', 'new_password_confirm': '12345678',
        })
        self.assertIn('new_password', weak.json())

    def test_reset_requests_are_rate_limited(self):
        for _ in range(10):
            self.post('/api/auth/password-reset/', {'email': 'x@example.com'})
        self.assertEqual(self.post('/api/auth/password-reset/', {'email': 'x@example.com'}).status_code, 429)


class ReminderTests(EmailTest):
    def task(self, user, hours, title='Essay', **extra):
        course = Course.objects.filter(user=user).first() or Course.objects.create(user=user, name='Bio', color='mint')
        return Assignment.objects.create(
            user=user, course=course, title=title, due_at=timezone.now() + timedelta(hours=hours), **extra
        )

    def test_reminder_sent_once_inside_window(self):
        user = self.make_user(reminder_hours_before=24)
        self.task(user, hours=5, title='Lab report')
        self.task(user, hours=30, title='Far away')  # outside the 24 h window
        self.assertEqual(send_due_reminders(), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Lab report', mail.outbox[0].body)
        self.assertNotIn('Far away', mail.outbox[0].body)
        self.assertEqual(send_due_reminders(), 0)  # never twice
        self.assertEqual(len(mail.outbox), 1)

    def test_one_email_lists_all_due_tasks(self):
        user = self.make_user()
        self.task(user, hours=2, title='Quiz prep')
        self.task(user, hours=3, title='Reading')
        send_due_reminders()
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('2 tasks due soon', mail.outbox[0].subject)

    def test_who_does_not_get_reminders(self):
        self.task(self.make_user('unverified', verified=False), hours=2)
        self.task(self.make_user('optedout', email_reminders=False), hours=2)
        done = self.make_user('done')
        self.task(done, hours=2, completed_at=timezone.now())
        self.task(self.make_user('overdue'), hours=-2)
        self.assertEqual(send_due_reminders(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_moving_the_deadline_allows_a_new_reminder(self):
        user = self.make_user()
        task = self.task(user, hours=2)
        send_due_reminders()
        task.due_at = timezone.now() + timedelta(hours=4)
        task.save()
        self.assertEqual(send_due_reminders(), 1)
        self.assertEqual(ReminderLog.objects.count(), 2)

    def test_due_time_shown_in_users_time_zone(self):
        user = self.make_user(timezone='America/New_York')
        self.task(user, hours=3)
        send_due_reminders()
        self.assertRegex(mail.outbox[0].body, r'due \w{3} \w{3} \d+, \d+:\d\d (AM|PM)')

    def test_management_command(self):
        from io import StringIO

        from django.core.management import call_command
        user = self.make_user()
        self.task(user, hours=1)
        out = StringIO()
        call_command('send_reminders', stdout=out)
        self.assertIn('Sent 1 reminder', out.getvalue())


class ReportEmailTests(EmailTest):
    @override_settings(REPORTS_EMAIL='owner@example.com')
    def test_owner_is_emailed_without_students_address(self):
        user = self.make_user()
        self.client.force_login(user)
        self.post('/api/reports/', {'kind': 'bug', 'message': 'The calendar went blank', 'page': 'Calendar'})
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['owner@example.com'])
        self.assertIn('The calendar went blank', message.body)
        self.assertIn(f'account #{user.pk}', message.body)
        self.assertNotIn('ana@example.com', message.body)

    @override_settings(REPORTS_EMAIL='')
    def test_no_email_when_not_configured(self):
        self.client.force_login(self.make_user())
        response = self.post('/api/reports/', {'message': 'Something odd happened'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(mail.outbox), 0)


class EventReminderTests(EmailTest):
    def event(self, user, minutes, title='Study group', **extra):
        start = timezone.now() + timedelta(minutes=minutes)
        return CalendarEvent.objects.create(
            user=user, title=title, start_at=start, end_at=start + timedelta(hours=1), **extra
        )

    def test_event_reminder_inside_window_once(self):
        user = self.make_user(event_reminder_minutes_before=60)
        self.event(user, minutes=45, title='Study group', location='Library')
        self.event(user, minutes=90, title='Too far')
        self.assertEqual(send_due_reminders(), 1)
        body = mail.outbox[0].body
        self.assertIn('Starting soon:', body)
        self.assertIn('Study group', body)
        self.assertIn('at Library', body)
        self.assertNotIn('Too far', body)
        self.assertEqual(mail.outbox[0].subject, 'Reminder: Study group starts soon')
        self.assertEqual(send_due_reminders(), 0)

    def test_tasks_and_events_share_one_email(self):
        user = self.make_user()
        TaskHelper.task(user, hours=3, title='Lab report')
        self.event(user, minutes=30, title='Club meeting')
        self.assertEqual(send_due_reminders(), 1)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.subject, 'Reminder: 1 due soon, 1 coming up')
        self.assertIn('Lab report', message.body)
        self.assertIn('Club meeting', message.body)

    def test_event_settings_are_separate_from_task_settings(self):
        user = self.make_user(email_reminders=False, event_reminders=True)
        TaskHelper.task(user, hours=2, title='Quiz prep')
        self.event(user, minutes=20, title='Tutoring')
        send_due_reminders()
        self.assertIn('Tutoring', mail.outbox[0].body)
        self.assertNotIn('Quiz prep', mail.outbox[0].body)

    def test_who_does_not_get_event_reminders(self):
        self.event(self.make_user('off', event_reminders=False), minutes=20)
        self.event(self.make_user('unverified', verified=False), minutes=20)
        self.event(self.make_user('done'), minutes=20, completed_at=timezone.now())
        self.event(self.make_user('started'), minutes=-5)
        self.assertEqual(send_due_reminders(), 0)

    def test_moving_an_event_allows_a_new_reminder(self):
        user = self.make_user()
        event = self.event(user, minutes=30)
        send_due_reminders()
        event.start_at = timezone.now() + timedelta(minutes=50)
        event.end_at = event.start_at + timedelta(hours=1)
        event.save()
        self.assertEqual(send_due_reminders(), 1)
        self.assertEqual(EventReminderLog.objects.count(), 2)

    def test_event_reminder_settings_via_api(self):
        user = self.make_user()
        self.client.force_login(user)
        body = self.client.patch('/api/auth/me/', {'event_reminders': False, 'event_reminder_minutes_before': 15},
                                 content_type=JSON).json()
        self.assertFalse(body['profile']['event_reminders'])
        self.assertEqual(body['profile']['event_reminder_minutes_before'], 15)
        bad = self.client.patch('/api/auth/me/', {'event_reminder_minutes_before': 45}, content_type=JSON)
        self.assertEqual(bad.status_code, 400)


class TaskHelper:
    @staticmethod
    def task(user, hours, title='Essay'):
        return Assignment.objects.create(user=user, title=title, due_at=timezone.now() + timedelta(hours=hours))


class PerItemReminderTests(EmailTest):
    def event(self, user, minutes, **extra):
        start = timezone.now() + timedelta(minutes=minutes)
        return CalendarEvent.objects.create(user=user, title=extra.pop('title', 'Event'), start_at=start,
                                            end_at=start + timedelta(hours=1), **extra)

    def task(self, user, hours, **extra):
        return Assignment.objects.create(user=user, title=extra.pop('title', 'Task'),
                                         due_at=timezone.now() + timedelta(hours=hours), **extra)

    def test_event_own_choice_overrides_default(self):
        user = self.make_user(event_reminder_minutes_before=15)  # default: 15 min
        self.event(user, minutes=100, title='Doctor', reminder_minutes=120)  # inside its own 2 h
        self.event(user, minutes=100, title='Uses default')  # outside the 15 min default
        send_due_reminders()
        self.assertIn('Doctor', mail.outbox[0].body)
        self.assertNotIn('Uses default', mail.outbox[0].body)

    def test_no_reminder_choice(self):
        user = self.make_user()
        self.event(user, minutes=10, reminder_minutes=0)
        self.task(user, hours=1, reminder_hours=0)
        self.assertEqual(send_due_reminders(), 0)

    def test_own_choice_works_even_with_default_switched_off(self):
        user = self.make_user(event_reminders=False, email_reminders=False)
        self.event(user, minutes=10, title='Explicit event', reminder_minutes=15)
        self.task(user, hours=30, title='Explicit exam', reminder_hours=48)
        self.event(user, minutes=10, title='Default event')
        send_due_reminders()
        body = mail.outbox[0].body
        self.assertIn('Explicit event', body)
        self.assertIn('Explicit exam', body)
        self.assertNotIn('Default event', body)

    def test_task_own_choice(self):
        user = self.make_user(reminder_hours_before=1)
        self.task(user, hours=40, title='Exam', reminder_hours=48)
        self.task(user, hours=40, title='Homework')
        send_due_reminders()
        self.assertIn('Exam', mail.outbox[0].body)
        self.assertNotIn('Homework', mail.outbox[0].body)

    def test_api_choices_and_validation(self):
        user = self.make_user()
        self.client.force_login(user)
        start = timezone.now() + timedelta(days=1)
        created = self.post('/api/events/', {
            'title': 'Club', 'start_at': start.isoformat(), 'end_at': (start + timedelta(hours=1)).isoformat(),
            'reminder_minutes': 30,
        }).json()
        self.assertEqual(created['reminder_minutes'], 30)
        bad = self.post('/api/events/', {
            'title': 'Club', 'start_at': start.isoformat(), 'end_at': start.isoformat(), 'reminder_minutes': 45,
        })
        self.assertEqual(bad.status_code, 400)
        task = self.post('/api/assignments/', {'title': 'Exam', 'due_at': start.isoformat(), 'reminder_hours': 0}).json()
        self.assertEqual(task['reminder_hours'], 0)
        default = self.post('/api/assignments/', {'title': 'HW', 'due_at': start.isoformat()}).json()
        self.assertIsNone(default['reminder_hours'])

    def test_changing_reminder_allows_a_fresh_one(self):
        user = self.make_user()
        event = self.event(user, minutes=30, reminder_minutes=60)
        send_due_reminders()
        self.client.force_login(user)
        self.client.patch(f'/api/events/{event.pk}/', {'reminder_minutes': 120}, content_type=JSON)
        self.assertEqual(EventReminderLog.objects.count(), 0)
        self.assertEqual(send_due_reminders(), 1)
        # Editing something else keeps the "already sent" record.
        self.client.patch(f'/api/events/{event.pk}/', {'title': 'Renamed'}, content_type=JSON)
        self.assertEqual(send_due_reminders(), 0)
