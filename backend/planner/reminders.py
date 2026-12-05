"""Due-date reminder emails. Run every ~15 minutes by `manage.py send_reminders`."""

import logging
from collections import defaultdict
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Assignment, ReminderLog

logger = logging.getLogger(__name__)

# The longest reminder setting (48 h); anything due later can't need one yet.
MAX_LEAD = timedelta(hours=48)


def due_reminders(now=None):
    """{user: [assignments]} that should get a reminder right now.

    A task qualifies when it's unfinished, due in the future, within the
    user's "remind me N hours before" window, the user wants reminders and has
    a confirmed email, and no reminder went out yet for this due date.
    """
    now = now or timezone.now()
    candidates = (
        Assignment.objects.filter(
            completed_at__isnull=True,
            due_at__gt=now,
            due_at__lte=now + MAX_LEAD,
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


def send_due_reminders(now=None):
    """Sends one email per user listing their due-soon tasks. Returns how many emails went out."""
    from core.emails import send_reminder  # core imports planner; avoid a cycle

    sent = 0
    for user, assignments in due_reminders(now).items():
        try:
            with transaction.atomic():
                # Log first: if two copies of the job overlap, the unique
                # constraint stops the second one from emailing again.
                ReminderLog.objects.bulk_create(
                    [ReminderLog(assignment=a, due_at=a.due_at) for a in assignments]
                )
                send_reminder(user, assignments)
            sent += 1
        except IntegrityError:
            continue  # another run already handled these
        except Exception:
            logger.exception('Reminder email to user %s failed; will retry next run', user.pk)
    return sent
