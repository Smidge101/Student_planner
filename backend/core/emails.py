"""Every email the app sends, in one place.

In development (no EMAIL_HOST in .env) Django prints emails to the terminal
instead of sending them, so all of this can be tried without an account.
"""

import logging
from html import escape
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.mail import EmailMultiAlternatives
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from planner import progress

logger = logging.getLogger(__name__)

VERIFY_SALT = 'studywebplanner.verify-email'
VERIFY_MAX_AGE = 60 * 60 * 24 * 3  # verification links work for 3 days


def _link(path, **params):
    query = f'?{urlencode(params)}' if params else ''
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}{query}"


def _send(to, subject, lines, button=None, reply_to=None):
    """Send a short email as plain text plus a simple HTML version.

    `lines` are paragraphs; `button` is an optional (label, url) call to action.
    """
    text = '\n\n'.join(lines)
    html_parts = [f'<p style="margin:0 0 14px">{escape(line)}</p>' for line in lines]
    if button:
        label, url = button
        text += f'\n\n{label}: {url}'
        html_parts.append(
            f'<p style="margin:22px 0"><a href="{escape(url)}" style="background:#7357c4;color:#fff;'
            f'padding:12px 22px;border-radius:999px;text-decoration:none;font-weight:700">{escape(label)}</a></p>'
            f'<p style="margin:0;color:#6c6385;font-size:13px">Or paste this link into your browser:<br>{escape(url)}</p>'
        )
    text += '\n\n- StudyWebPlanner'
    html = (
        '<div style="font-family:Nunito,Segoe UI,Arial,sans-serif;max-width:520px;margin:auto;padding:24px;'
        'color:#2b2340;background:#f6f1fd;border-radius:18px">'
        '<p style="font-weight:800;font-size:18px;color:#7357c4;margin:0 0 18px">&#9733; StudyWebPlanner</p>'
        + ''.join(html_parts)
        + '</div>'
    )
    message = EmailMultiAlternatives(
        subject, text, settings.DEFAULT_FROM_EMAIL, [to], reply_to=[reply_to] if reply_to else None,
    )
    message.attach_alternative(html, 'text/html')
    message.send()


def safely(send, *args):
    """Run one of the send_* functions; never let a mail problem break the
    request around it. Returns True if the email went out.

    Without a verified domain, Resend refuses recipients other than the
    account owner, so sign-up and password reset must still work then.
    """
    try:
        send(*args)
        return True
    except Exception:
        logger.exception('Could not send %s', getattr(send, '__name__', 'email'))
        return False


def _greeting(user):
    return f'Hi {user.profile.display_name or user.full_name.split(" ")[0] or user.username},'


# ---------- Email verification ----------

def make_verify_token(user):
    """Signed link payload: only valid for this user *and* this address, so a
    link for an old email stops working once the email changes."""
    return signing.dumps({'u': user.pk, 'e': user.email}, salt=VERIFY_SALT)


def read_verify_token(token):
    """Returns (user_id, email) or raises signing.BadSignature (incl. expired)."""
    data = signing.loads(token, salt=VERIFY_SALT, max_age=VERIFY_MAX_AGE)
    return data['u'], data['e']


def send_verification(user):
    _send(
        user.email,
        'Confirm your email for StudyWebPlanner',
        [
            _greeting(user),
            'Please confirm this is your email address so we can send you due-date reminders.',
            "If you didn't create a StudyWebPlanner account, you can ignore this email.",
        ],
        button=('Confirm my email', _link('/verify-email', token=make_verify_token(user))),
    )


# ---------- Password reset ----------

def send_password_reset(user):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    _send(
        user.email,
        'Reset your StudyWebPlanner password',
        [
            _greeting(user),
            'Someone (hopefully you) asked to reset your password. The link works once, for 1 hour.',
            "If you didn't ask for this, ignore this email and your password stays the same.",
        ],
        button=('Choose a new password', _link('/reset-password', uid=uid, token=token)),
    )


# ---------- Due-date reminders ----------

def _local(dt, tz):
    """"Sat Dec 5, 2:30 PM" in the student's time zone."""
    return dt.astimezone(tz).strftime('%a %b %d, %I:%M %p').replace(' 0', ' ')


def send_reminder(user, assignments=(), events=()):
    """One email listing tasks that are due soon and events that start soon."""
    tz = ZoneInfo(user.profile.timezone)
    lines = [_greeting(user)]
    if assignments:
        lines.append('Due soon:')
        for a in assignments:
            course = f' ({a.course.name})' if a.course else ''
            xp = progress.XP_BY_KIND[a.kind]
            lines.append(
                f'• {a.title}{course}: {a.get_kind_display().lower()} due {_local(a.due_at, tz)} '
                f'(+{xp} XP when you finish it)'
            )
    if events:
        lines.append('Starting soon:')
        for e in events:
            where = f' at {e.location}' if e.location else ''
            course = f' ({e.course.name})' if e.course else ''
            lines.append(f'• {e.title}{course}: starts {_local(e.start_at, tz)}{where}')
    lines.append('You can change or turn off these reminders on the Settings page, under Notifications.')

    items = [*assignments, *events]
    if len(items) == 1:
        thing = items[0]
        subject = f'Reminder: {thing.title} ' + ('is due soon' if assignments else 'starts soon')
    elif not events:
        subject = f'Reminder: {len(items)} tasks due soon'
    elif not assignments:
        subject = f'Reminder: {len(items)} events coming up'
    else:
        subject = f'Reminder: {len(assignments)} due soon, {len(events)} coming up'
    _send(
        user.email,
        subject,
        lines,
        button=('Open StudyWebPlanner', _link('/calendar' if not assignments else '/dashboard')),
    )


# ---------- Bug reports to the site owner ----------

def notify_owner_of_report(report):
    """Tells the owner a Help-page message arrived. Leaves the student's email
    out (only their account id), matching the privacy page."""
    if not settings.REPORTS_EMAIL:
        return
    if report.kind == report.Kind.CONTACT:
        # The sender typed their email so you can answer: "Reply" goes to them.
        sender = [f'From: {report.contact_name} <{report.contact_email}>']
        if report.user_id:
            sender.append(f'(logged in as account #{report.user_id})')
    else:
        sender = [f'From account #{report.user_id}' if report.user_id else 'From a deleted account']
    try:
        _send(
            settings.REPORTS_EMAIL,
            f'[StudyWebPlanner] New {report.get_kind_display().lower()}',
            [
                f'Type: {report.get_kind_display()}',
                f'Page: {report.page or "(not given)"}',
                *sender,
                'Message:',
                report.message,
            ],
            button=('Open in admin', f"{settings.BACKEND_URL.rstrip('/')}/admin/planner/bugreport/{report.pk}/change/"),
            reply_to=report.contact_email or None,
        )
    except Exception:  # a mail outage must never lose the report itself
        logger.exception('Could not email bug report %s', report.pk)


def notify_owner_of_feedback(report):
    """Demo feedback to the owner (same address as bug reports)."""
    if not settings.REPORTS_EMAIL:
        return
    try:
        _send(
            settings.REPORTS_EMAIL,
            f'[StudyWebPlanner] Demo feedback: {report.get_would_use_display()}',
            [
                f'Would they use it? {report.get_would_use_display()}',
                'Comment:',
                report.message or '(no comment)',
            ],
            button=('Open in admin', f"{settings.BACKEND_URL.rstrip('/')}/admin/planner/bugreport/{report.pk}/change/"),
        )
    except Exception:
        logger.exception('Could not email demo feedback %s', report.pk)
