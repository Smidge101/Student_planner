"""Demo accounts: one click on "Try the demo" gives each visitor their own
temporary account full of realistic sample data.

Every visitor gets a separate account, so nobody sees or breaks anyone
else's demo. Accounts are deleted 24 hours after creation (by the job that
runs every 15 minutes). They can't change email or password and never get
emails, so they can't be used to send mail to anyone.
"""

import secrets
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from planner import progress
from planner.models import (
    Achievement,
    Assignment,
    CalendarEvent,
    ClassMeeting,
    Course,
    DemoVisit,
    PomodoroSession,
    Term,
    UserAchievement,
    XPEvent,
)

User = get_user_model()

DEMO_LIFETIME = timedelta(hours=24)
# Safety cap: if someone scripts the button, the oldest demos are removed first.
MAX_DEMO_ACCOUNTS = 300

# (name, color, [(weekday, start, end, room)])  weekday 0 = Monday
COURSES = [
    ('Computer Science 101', 'lavender', [(0, '10:00', '11:15', 'Room 204'), (2, '10:00', '11:15', 'Room 204')]),
    ('Calculus II', 'pink', [(1, '13:00', '14:15', 'Hall B'), (3, '13:00', '14:15', 'Hall B')]),
    ('Biology', 'mint', [(0, '09:00', '09:50', 'Lab 3'), (2, '09:00', '09:50', 'Lab 3'), (4, '09:00', '09:50', 'Lab 3')]),
    ('English Literature', 'sky', [(3, '15:30', '17:00', 'Library 2F')]),
]

# Finished work: (course index, title, kind, days ago it was due, days ago it was finished)
DONE_TASKS = [
    (0, 'Lab 1: Hello, Python', 'homework', 20, 21),
    (1, 'Problem set 1', 'homework', 18, 19),
    (2, 'Cell structure worksheet', 'homework', 17, 17),
    (0, 'Quiz 1: variables and loops', 'quiz', 15, 15),
    (3, 'Reading response: chapters 1-3', 'homework', 14, 15),
    (1, 'Problem set 2', 'homework', 11, 12),
    (2, 'Quiz: mitosis', 'quiz', 10, 10),
    (0, 'Lab 2: functions', 'homework', 8, 9),
    (3, 'Short essay draft', 'homework', 6, 7),
    (1, 'Quiz 2: integration by parts', 'quiz', 4, 4),
    (2, 'Midterm exam', 'exam', 3, 3),
    (0, 'Lab 3: lists and dictionaries', 'homework', 1, 2),
]

# Upcoming work: (course index, title, kind, days from today, local due time)
OPEN_TASKS = [
    (2, 'Lab report: enzymes', 'homework', -1, '23:59'),          # overdue
    (0, 'Lab 4: recursion', 'homework', 0, '23:59'),
    (1, 'Problem set 4', 'homework', 1, '17:00'),
    (3, 'Essay: final draft', 'homework', 3, '23:59'),
    (0, 'Midterm exam', 'exam', 5, '10:00'),
    (1, 'Quiz 3: series', 'quiz', 6, '13:00'),
]

# (course index or None, title, place, days from today, start, end, done)
EVENTS = [
    (None, 'Study group', 'Library, room 3', 0, '18:00', '19:30', False),
    (1, 'Office hours', 'Math building 210', 1, '15:00', '16:00', False),
    (None, 'Robotics club', 'Student Union', 2, '17:30', '19:00', False),
    (0, 'Exam review session', 'Room 204', 4, '16:00', '17:30', False),
    (None, 'Study group', 'Library, room 3', -2, '18:00', '19:30', True),
]


def _parse(hhmm):
    h, m = hhmm.split(':')
    return time(int(h), int(m))


@transaction.atomic
def create_demo_user(tz_name='UTC'):
    """Create one demo account with sample data. Returns the user."""
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz, tz_name = ZoneInfo('UTC'), 'UTC'
    now = timezone.now()
    today = now.astimezone(tz).date()

    def at(day_offset, hhmm):
        """A local date/time `day_offset` days from today, as an aware datetime."""
        return datetime.combine(today + timedelta(days=day_offset), _parse(hhmm), tz)

    tag = secrets.token_hex(5)
    user = User.objects.create_user(
        username=f'demo_{tag}',
        email=f'demo_{tag}@demo.invalid',  # .invalid never delivers mail
        full_name='Alex Demo',
    )
    user.set_unusable_password()  # can only be reached through the demo button
    user.save(update_fields=['password'])
    profile = user.profile
    profile.is_demo = True
    profile.display_name = 'Alex'
    profile.timezone = tz_name
    profile.email_reminders = False
    profile.event_reminders = False
    profile.save()

    term = Term.objects.create(
        user=user, name='This semester',
        start_date=today - timedelta(days=60), end_date=today + timedelta(days=45),
    )
    courses = []
    for name, color, meetings in COURSES:
        course = Course.objects.create(user=user, term=term, name=name, color=color)
        ClassMeeting.objects.bulk_create(
            ClassMeeting(course=course, weekday=d, start_time=_parse(s), end_time=_parse(e), location=room)
            for d, s, e, room in meetings
        )
        courses.append(course)

    # Finished work, with XP awarded the normal way, then dated in the past
    # so the XP history and progress look like a few weeks of use.
    for ci, title, kind, due_ago, done_ago in DONE_TASKS:
        task = Assignment.objects.create(
            user=user, course=courses[ci], title=title, kind=kind, due_at=at(-due_ago, '23:59'),
        )
        progress.complete_assignment(task)
        finished = at(-done_ago, '20:00')
        Assignment.objects.filter(pk=task.pk).update(completed_at=finished, created_at=finished - timedelta(days=5))
        XPEvent.objects.filter(assignment=task).update(created_at=finished)

    for ci, title, kind, days, hhmm in OPEN_TASKS:
        Assignment.objects.create(user=user, course=courses[ci], title=title, kind=kind, due_at=at(days, hhmm))

    for ci, title, place, days, start, end, done in EVENTS:
        event = CalendarEvent.objects.create(
            user=user, course=courses[ci] if ci is not None else None, title=title,
            location=place, start_at=at(days, start), end_at=at(days, end),
        )
        if done:
            progress.complete_event(event)
            XPEvent.objects.filter(event=event).update(created_at=at(days, end))

    # A finished 4-hour Pomodoro session (it unlocks a hidden badge) and a shorter one.
    for days_ago, work, rest, sets in [(5, 50, 10, 4), (1, 25, 5, 3)]:
        started = at(-days_ago, '13:00')
        session = PomodoroSession.objects.create(
            user=user, work_minutes=work, break_minutes=rest, planned_sets=sets, completed_sets=sets,
        )
        ended = started + timedelta(minutes=sets * (work + rest))
        PomodoroSession.objects.filter(pk=session.pk).update(started_at=started, ended_at=ended)
        XPEvent.objects.create(
            user=user, source=XPEvent.Source.POMODORO, pomodoro=session,
            amount=progress.pomodoro_block_xp(work) * sets + (work * sets) // progress.POMODORO_BONUS_PER_MINUTES,
        )
        XPEvent.objects.filter(pomodoro=session).update(created_at=ended)

    # Badges: one shown as an "Achievement unlocked" popup on arrival, one
    # revealed hidden badge, both already earned by the data above.
    for slug, seen, days_ago in [('study-study-study', True, 5), ('baby-steps', False, 0)]:
        achievement = Achievement.objects.filter(slug=slug).first()
        if achievement:
            ua = UserAchievement.objects.create(user=user, achievement=achievement, seen=seen)
            UserAchievement.objects.filter(pk=ua.pk).update(unlocked_at=now - timedelta(days=days_ago))

    DemoVisit.objects.create()
    _enforce_cap()
    return user


def _enforce_cap():
    extra = User.objects.filter(profile__is_demo=True).count() - MAX_DEMO_ACCOUNTS
    if extra > 0:
        oldest = User.objects.filter(profile__is_demo=True).order_by('date_joined').values_list('pk', flat=True)[:extra]
        User.objects.filter(pk__in=list(oldest)).delete()


def delete_expired_demo_accounts(now=None):
    """Delete demo accounts older than DEMO_LIFETIME. Returns how many."""
    cutoff = (now or timezone.now()) - DEMO_LIFETIME
    expired = User.objects.filter(profile__is_demo=True, date_joined__lt=cutoff)
    count = expired.count()
    expired.delete()  # their classes, tasks, events and XP cascade
    return count
