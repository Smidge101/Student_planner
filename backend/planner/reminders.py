"""Reminder emails for due tasks and upcoming calendar events.

Run every ~15 minutes (`manage.py send_reminders`, or the protected URL the
GitHub Actions schedule calls). Each student gets at most one email per run,
listing every task and event that just entered their reminder window.
"""

import logging
from collections import defaultdict
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Assignment, CalendarEvent, EventReminderLog, ReminderLog

logger = logging.getLogger(__name__)

# Longest settings (48 h for tasks, 24 h for events): nothing later needs a reminder yet.
MAX_TASK_LEAD = timedelta(hours=48)
MAX_EVENT_LEAD = timedelta(hours=24)


def due_tasks(now):
    """{user: [assignments]} inside each user's "N hours before" window, not yet reminded."""
    candidates = (
        Assignment.objects.filter(
            completed_at__isnull=True,
            due_at__gt=now,
            due_at__lte=now + MAX_TASK_LEAD,
            user__is_active=True,
            user__profile__email_reminders=True,
            user__profile__email_verified=True,
        )
        .exclude(reminders__due_at=F('due_at'))  # already reminded for this due date
        .select_related('user__profile', 'course')
        .order_by('due_at')
    )
    by_user = defaultdict(list)
    for a in candidates:
        if a.due_at <= now + timedelta(hours=a.user.profile.reminder_hours_before):
            by_user[a.user].append(a)
    return by_user


def upcoming_events(now):
    """{user: [events]} starting inside each user's "N minutes before" window, not yet reminded."""
    candidates = (
        CalendarEvent.objects.filter(
            completed_at__isnull=True,
            start_at__gt=now,
            start_at__lte=now + MAX_EVENT_LEAD,
            user__is_active=True,
            user__profile__event_reminders=True,
            user__profile__email_verified=True,
        )
        .exclude(reminders__start_at=F('start_at'))  # already reminded for this start time
        .select_related('user__profile', 'course')
        .order_by('start_at')
    )
    by_user = defaultdict(list)
    for e in candidates:
        if e.start_at <= now + timedelta(minutes=e.user.profile.event_reminder_minutes_before):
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
