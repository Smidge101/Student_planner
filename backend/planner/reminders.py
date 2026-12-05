"""Reminder emails for due tasks and upcoming calendar events.

Run every ~15 minutes (`manage.py send_reminders`, or the protected URL the
GitHub Actions schedule calls). Each student gets at most one email per run,
listing every task and event that just entered their reminder window.
"""

import logging
from collections import defaultdict
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import NO_REMINDER, Assignment, CalendarEvent, EventReminderLog, ReminderLog

logger = logging.getLogger(__name__)

# Longest choices (48 h for tasks, 24 h for events): nothing later needs a reminder yet.
MAX_TASK_LEAD = timedelta(hours=48)
MAX_EVENT_LEAD = timedelta(hours=24)


def task_lead(task):
    """The task's own choice, or the user's default. None = no reminder."""
    if task.reminder_hours == NO_REMINDER:
        return None
    if task.reminder_hours is not None:
        return timedelta(hours=task.reminder_hours)
    profile = task.user.profile
    return timedelta(hours=profile.reminder_hours_before) if profile.email_reminders else None


def event_lead(event):
    """The event's own choice, or the user's default. None = no reminder."""
    if event.reminder_minutes == NO_REMINDER:
        return None
    if event.reminder_minutes is not None:
        return timedelta(minutes=event.reminder_minutes)
    profile = event.user.profile
    return timedelta(minutes=profile.event_reminder_minutes_before) if profile.event_reminders else None


def due_tasks(now):
    """{user: [assignments]} inside their reminder window, not yet reminded.

    A task's own "Remind me" choice wins; tasks left on "use my default"
    follow Settings, including its on/off switch.
    """
    candidates = (
        Assignment.objects.filter(
            Q(reminder_hours__gt=0) | Q(reminder_hours__isnull=True, user__profile__email_reminders=True),
            completed_at__isnull=True,
            due_at__gt=now,
            due_at__lte=now + MAX_TASK_LEAD,
            user__is_active=True,
            user__profile__email_verified=True,
        )
        .exclude(reminders__due_at=F('due_at'))  # already reminded for this due date
        .select_related('user__profile', 'course')
        .order_by('due_at')
    )
    by_user = defaultdict(list)
    for a in candidates:
        lead = task_lead(a)
        if lead is not None and a.due_at <= now + lead:
            by_user[a.user].append(a)
    return by_user


def upcoming_events(now):
    """{user: [events]} starting inside their reminder window, not yet reminded.
    Same rule as tasks: the event's own choice wins over the default."""
    candidates = (
        CalendarEvent.objects.filter(
            Q(reminder_minutes__gt=0) | Q(reminder_minutes__isnull=True, user__profile__event_reminders=True),
            completed_at__isnull=True,
            start_at__gt=now,
            start_at__lte=now + MAX_EVENT_LEAD,
            user__is_active=True,
            user__profile__email_verified=True,
        )
        .exclude(reminders__start_at=F('start_at'))  # already reminded for this start time
        .select_related('user__profile', 'course')
        .order_by('start_at')
    )
    by_user = defaultdict(list)
    for e in candidates:
        lead = event_lead(e)
        if lead is not None and e.start_at <= now + lead:
            by_user[e.user].append(e)
    return by_user


def send_due_reminders(now=None):
    """Sends one email per user covering their due tasks and upcoming events.
    Returns how many emails went out."""
    from core.emails import send_reminder  # core imports planner; avoid a cycle

    now = now or timezone.now()
    tasks = due_tasks(now)
    events = upcoming_events(now)
    sent = 0
    for user in {*tasks, *events}:
        user_tasks, user_events = tasks.get(user, []), events.get(user, [])
        try:
            with transaction.atomic():
                # Log first: if two copies of the job overlap, the unique
                # constraints stop the second one from emailing again.
                ReminderLog.objects.bulk_create([ReminderLog(assignment=a, due_at=a.due_at) for a in user_tasks])
                EventReminderLog.objects.bulk_create(
                    [EventReminderLog(event=e, start_at=e.start_at) for e in user_events]
                )
                send_reminder(user, user_tasks, user_events)
            sent += 1
        except IntegrityError:
            continue  # another run already handled these
        except Exception:
            logger.exception('Reminder email to user %s failed; will retry next run', user.pk)
    return sent
