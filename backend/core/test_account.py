"""Settings and account management API tests."""

from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from planner import progress
from planner.models import Assignment, BugReport, Course, Term, XPEvent

User = get_user_model()
JSON = 'application/json'
PASSWORD = 'pastel-planner-42'


class AccountTest(TestCase):
    def setUp(self):
        cache.clear()  # reset rate limits
        self.ana = User.objects.create_user('ana', 'ana@example.com', PASSWORD, full_name='Ana Lopez')
        self.client.force_login(self.ana)

    def post(self, url, data):
        return self.client.post(url, data, content_type=JSON)

    def patch(self, data):
        return self.client.patch('/api/auth/me/', data, content_type=JSON)


class ProfileSettingsTests(AccountTest):
    def test_change_names(self):
        body = self.patch({'full_name': '  Ana María Lopez ', 'display_name': 'Ana M'}).json()
        self.assertEqual(body['full_name'], 'Ana María Lopez')
        self.assertEqual(body['display_name'], 'Ana M')

    def test_blank_full_name_rejected_and_nothing_saved(self):
        response = self.patch({'full_name': '  ', 'display_name': 'Changed'})
        self.assertEqual(response.status_code, 400)
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.full_name, 'Ana Lopez')
        self.assertEqual(self.ana.profile.display_name, '')

    def test_notification_settings(self):
        body = self.patch({'email_reminders': False, 'reminder_hours_before': 6}).json()
        self.assertFalse(body['profile']['email_reminders'])
        self.assertEqual(body['profile']['reminder_hours_before'], 6)
        self.assertEqual(self.patch({'reminder_hours_before': 5}).status_code, 400)


class ChangePasswordTests(AccountTest):
    def change(self, current=PASSWORD, new='lavender-skies-77', confirm=None):
        return self.post('/api/auth/change-password/', {
            'current_password': current, 'new_password': new,
            'new_password_confirm': new if confirm is None else confirm,
        })

    def test_change_password_and_stay_logged_in(self):
        self.assertEqual(self.change().status_code, 200)
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password('lavender-skies-77'))
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 200)

    def test_wrong_current_password(self):
        response = self.change(current='nope')
        self.assertEqual(response.status_code, 400)
        self.assertIn('current_password', response.json())

    def test_mismatch_and_weak_passwords(self):
        self.assertIn('new_password_confirm', self.change(confirm='different-one-99').json())
        self.assertIn('new_password', self.change(new='12345678').json())
        self.ana.refresh_from_db()
        self.assertTrue(self.ana.check_password(PASSWORD))


class ChangeEmailTests(AccountTest):
    def test_change_email(self):
        response = self.post('/api/auth/change-email/', {'email': 'New@Example.com', 'current_password': PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['email'], 'new@example.com')

    def test_needs_password_and_unique_email(self):
        User.objects.create_user('ben', 'ben@example.com', PASSWORD)
        self.assertEqual(self.post('/api/auth/change-email/', {
            'email': 'x@example.com', 'current_password': 'wrong',
        }).status_code, 400)
        taken = self.post('/api/auth/change-email/', {'email': 'BEN@example.com', 'current_password': PASSWORD})
        self.assertIn('email', taken.json())
        self.ana.refresh_from_db()
        self.assertEqual(self.ana.email, 'ana@example.com')


class DeleteAccountTests(AccountTest):
    def test_wrong_password_keeps_account(self):
        response = self.post('/api/auth/delete-account/', {'current_password': 'wrong'})
        self.assertEqual(response.status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.ana.pk).exists())

    def test_delete_removes_everything_and_logs_out(self):
        course = Course.objects.create(user=self.ana, name='Bio', color='mint')
        task = Assignment.objects.create(user=self.ana, course=course, title='Lab', due_at=timezone.now())
        progress.complete_assignment(task)
        BugReport.objects.create(user=self.ana, message='The calendar is great')

        response = self.post('/api/auth/delete-account/', {'current_password': PASSWORD})
        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.ana.pk).exists())
        self.assertFalse(Course.objects.exists())
        self.assertFalse(Assignment.objects.exists())
        self.assertFalse(XPEvent.objects.exists())
        # The report the owner already received stays, without the account.
        self.assertIsNone(BugReport.objects.get().user)
        self.assertEqual(self.client.get('/api/auth/me/').status_code, 403)

    def test_sensitive_endpoints_need_login(self):
        self.client.logout()
        for url in ['/api/auth/change-password/', '/api/auth/change-email/', '/api/auth/delete-account/']:
            self.assertEqual(self.post(url, {}).status_code, 403, url)


class SemesterTests(AccountTest):
    def test_deleting_a_semester_keeps_its_classes(self):
        term = Term.objects.create(user=self.ana, name='Fall', start_date=date(2026, 8, 24), end_date=date(2026, 12, 12))
        course = Course.objects.create(user=self.ana, term=term, name='Bio', color='mint')
        self.assertEqual(self.client.delete(f'/api/terms/{term.pk}/').status_code, 204)
        course.refresh_from_db()
        self.assertIsNone(course.term)

    def test_class_can_be_put_in_a_semester(self):
        term = Term.objects.create(user=self.ana, name='Fall', start_date=date(2026, 8, 24), end_date=date(2026, 12, 12))
        response = self.post('/api/courses/', {'name': 'Bio', 'color': 'mint', 'term': term.pk})
        self.assertEqual(response.json()['term'], term.pk)

    def test_cannot_use_another_users_semester(self):
        ben = User.objects.create_user('ben', 'ben@example.com', PASSWORD)
        bens = Term.objects.create(user=ben, name='Ben', start_date=date(2026, 1, 1), end_date=date(2026, 5, 1))
        response = self.post('/api/courses/', {'name': 'Bio', 'color': 'mint', 'term': bens.pk})
        self.assertEqual(response.status_code, 400)


class BugReportTests(AccountTest):
    def test_send_and_list_own_reports(self):
        response = self.post('/api/reports/', {'kind': 'bug', 'message': 'The timer froze on me', 'page': '/pomodoro'})
        self.assertEqual(response.status_code, 201, response.content)
        ben = User.objects.create_user('ben', 'ben@example.com', PASSWORD)
        BugReport.objects.create(user=ben, message='Ben report text')
        reports = self.client.get('/api/reports/').json()
        self.assertEqual([r['message'] for r in reports], ['The timer froze on me'])
        self.assertEqual(BugReport.objects.get(user=self.ana).page, '/pomodoro')

    def test_too_short_report_rejected(self):
        self.assertEqual(self.post('/api/reports/', {'message': 'bad'}).status_code, 400)

    def test_reports_are_rate_limited(self):
        for i in range(5):
            self.assertEqual(self.post('/api/reports/', {'message': f'Report number {i} here'}).status_code, 201)
        self.assertEqual(self.post('/api/reports/', {'message': 'One report too many'}).status_code, 429)
        self.assertEqual(self.client.get('/api/reports/').status_code, 200)  # reading isn't limited

    def test_reports_cannot_be_edited_or_deleted(self):
        report = self.post('/api/reports/', {'message': 'Something is off here'}).json()
        self.assertEqual(self.client.delete(f"/api/reports/{report['id']}/").status_code, 405)


class AdminPrivacyTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser('owner', 'owner@example.com', PASSWORD)
        self.student = User.objects.create_user('stu', 'stu@example.com', PASSWORD, full_name='Stu Dent')
        Course.objects.create(user=self.student, name='Secret Seminar', color='mint')
        Assignment.objects.create(user=self.student, title='Private diary entry', due_at=timezone.now() + timedelta(days=1))
        self.client.force_login(self.owner)

    def test_user_page_has_no_password_or_student_work(self):
        page = self.client.get(f'/admin/core/user/{self.student.pk}/change/').content.decode()
        self.assertIn('stu@example.com', page)
        self.assertNotIn('pbkdf2', page)
        self.assertNotIn('Secret Seminar', page)

    def test_delete_confirmation_shows_counts_not_titles(self):
        page = self.client.get(f'/admin/core/user/{self.student.pk}/delete/').content.decode()
        self.assertNotIn('Secret Seminar', page)
        self.assertNotIn('Private diary entry', page)
        self.assertIn('stu', page)

    def test_student_models_are_not_in_admin(self):
        self.assertEqual(self.client.get('/admin/planner/course/').status_code, 404)
        self.assertEqual(self.client.get('/admin/planner/assignment/').status_code, 404)


class TourTests(AccountTest):
    def test_new_accounts_see_the_tour_until_it_is_done(self):
        self.assertFalse(self.client.get('/api/auth/me/').json()['profile']['tour_done'])
        self.assertTrue(self.patch({'tour_done': True}).json()['profile']['tour_done'])
        self.ana.profile.refresh_from_db()
        self.assertTrue(self.ana.profile.tour_done)
