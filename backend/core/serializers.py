from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from planner import progress
from planner.models import EVENT_REMINDER_MINUTES, TASK_REMINDER_HOURS, Profile, validate_timezone

User = get_user_model()


class SignupSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    username = serializers.RegexField(
        r'^[A-Za-z0-9_.-]{3,30}$',
        error_messages={
            'invalid': 'Use 3-30 letters, numbers, dots, dashes or underscores.'
        },
    )
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)
    email_reminders = serializers.BooleanField(default=True)
    # The browser's zone, e.g. "America/New_York"; used for weeks and reminders.
    timezone = serializers.CharField(required=False, validators=[validate_timezone])

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError('That username is taken.')
        return value

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        # Run Django's password rules (length, common passwords, too similar to
        # the username/email, all numbers) against an unsaved user.
        candidate = User(username=data['username'], email=data['email'], full_name=data['full_name'])
        try:
            validate_password(data['password'], user=candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'password': list(exc.messages)})
        return data

    def create(self, data):
        user = User.objects.create_user(
            username=data['username'],
            email=data['email'],
            password=data['password'],
            full_name=data['full_name'].strip(),
        )
        user.profile.email_reminders = data['email_reminders']
        user.profile.timezone = data.get('timezone', 'UTC')
        user.profile.save(update_fields=['email_reminders', 'timezone'])
        return user




class ProfileUpdateSerializer(serializers.ModelSerializer):
    """The profile fields the dashboard and settings can change."""

    reminder_hours_before = serializers.ChoiceField(choices=TASK_REMINDER_HOURS, required=False)
    event_reminder_minutes_before = serializers.ChoiceField(choices=EVENT_REMINDER_MINUTES, required=False)

    class Meta:
        model = Profile
        fields = [
            'display_name', 'theme_mode', 'accent_color', 'timezone',
            'email_reminders', 'reminder_hours_before',
            'event_reminders', 'event_reminder_minutes_before', 'tour_done',
        ]

    def validate_display_name(self, value):
        return value.strip()


class FullNameSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)

    def validate_full_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Enter your name.')
        return value


class CurrentPasswordMixin(serializers.Serializer):
    """Sensitive changes need the current password, so someone at an
    unlocked laptop can't take over the account."""

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context['request'].user.check_password(value):
            raise serializers.ValidationError('That password is not right.')
        return value


class ChangePasswordSerializer(CurrentPasswordMixin):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, data):
        if data['new_password'] != data['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': 'Passwords do not match.'})
        try:
            validate_password(data['new_password'], user=self.context['request'].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})
        return data


class ChangeEmailSerializer(CurrentPasswordMixin):
    email = serializers.EmailField()

    def validate_email(self, value):
        value = value.strip().lower()
        user = self.context['request'].user
        if User.objects.filter(email__iexact=value).exclude(pk=user.pk).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value


class DeleteAccountSerializer(CurrentPasswordMixin):
    pass


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


def me_payload(user):
    """Everything the dashboard header needs: who, theme, XP and level."""
    profile = user.profile
    xp = progress.total_xp(user)
    level = progress.level_for_xp(xp)
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'full_name': user.full_name,
        'display_name': profile.display_name or user.full_name.split(' ')[0] or user.username,
        'profile': {
            'timezone': profile.timezone,
            'theme_mode': profile.theme_mode,
            'accent_color': profile.accent_color,
            'email_reminders': profile.email_reminders,
            'reminder_hours_before': profile.reminder_hours_before,
            'event_reminders': profile.event_reminders,
            'event_reminder_minutes_before': profile.event_reminder_minutes_before,
            'email_verified': profile.email_verified,
            'is_demo': profile.is_demo,
            'tour_done': profile.tour_done,
        },
        'xp': xp,
        'level': level,
        'level_xp': progress.xp_for_level(level),
        'next_level_xp': progress.xp_for_level(level + 1),
    }


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, data):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_str
        from django.utils.http import urlsafe_base64_decode

        # A form-level error ("non_field_errors"), which the page shows on top.
        invalid = serializers.ValidationError('This reset link is invalid or has expired. Ask for a new one.')
        try:
            user = User.objects.get(pk=force_str(urlsafe_base64_decode(data['uid'])))
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            raise invalid
        if not default_token_generator.check_token(user, data['token']):
            raise invalid
        if data['new_password'] != data['new_password_confirm']:
            raise serializers.ValidationError({'new_password_confirm': 'Passwords do not match.'})
        try:
            validate_password(data['new_password'], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({'new_password': list(exc.messages)})
        data['user'] = user
        return data


class ContactSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    email = serializers.EmailField()
    message = serializers.CharField(max_length=4000)
    # Hidden on the page; people leave it empty, spam bots fill in every field.
    website = serializers.CharField(required=False, allow_blank=True)

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError('Tell us your name.')
        return value

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError('Tell us a little more (at least 10 characters).')
        return value


class DemoFeedbackSerializer(serializers.Serializer):
    would_use = serializers.ChoiceField(choices=['yes', 'maybe', 'no'])
    comment = serializers.CharField(max_length=2000, required=False, allow_blank=True)
