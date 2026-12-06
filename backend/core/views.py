from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.db import transaction
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from django.core import signing

from . import demo, emails
from .serializers import (
    ChangeEmailSerializer,
    ChangePasswordSerializer,
    ContactSerializer,
    DemoFeedbackSerializer,
    DeleteAccountSerializer,
    FullNameSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    SignupSerializer,
    me_payload,
)

User = get_user_model()


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    return Response({
        "status": "success",
        "message": "StudyWebPlanner backend is running!"
    })


@api_view(['GET'])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf(request):
    """Sets the csrftoken cookie. The React app calls this once on load and
    sends the cookie's value back in the X-CSRFToken header on every POST."""
    return Response(status=status.HTTP_204_NO_CONTENT)


class AnonymousAuthView(APIView):
    """Base for login and signup.

    DRF only checks CSRF for requests that are already logged in, so these two
    check it themselves; otherwise another site could log a visitor into an
    attacker's account. Attempts are rate limited per IP.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        SessionAuthentication().enforce_csrf(request)


class SignupView(AnonymousAuthView):
    def post(self, request):
        serializer = SignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        login(request, user)
        emails.safely(emails.send_verification, user)  # the account works either way
        return Response(me_payload(user), status=status.HTTP_201_CREATED)


class LoginView(AnonymousAuthView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        username = serializer.validated_data['username'].strip()
        # Usernames are matched case-insensitively ("Ana" logs in as "ana").
        match = User.objects.filter(username__iexact=username).values_list('username', flat=True).first()
        user = authenticate(
            request,
            username=match or username,
            password=serializer.validated_data['password'],
        )
        if user is None:
            # Same message whether the username or the password was wrong.
            return Response(
                {'detail': 'Incorrect username or password.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        login(request, user)
        return Response(me_payload(user))


@api_view(['POST'])
def logout_view(request):
    logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(['GET', 'PATCH'])
def me(request):
    """GET: who is logged in. PATCH: name, theme, time zone and notification settings."""
    if request.method == 'PATCH':
        data = dict(request.data)
        name = None
        if 'full_name' in data:
            name = FullNameSerializer(data={'full_name': data.pop('full_name')})
            name.is_valid(raise_exception=True)
        profile = ProfileUpdateSerializer(request.user.profile, data=data, partial=True)
        profile.is_valid(raise_exception=True)
        with transaction.atomic():
            profile.save()
            if name:
                request.user.full_name = name.validated_data['full_name']
                request.user.save(update_fields=['full_name'])
    return Response(me_payload(request.user))


class SensitiveAccountView(APIView):
    """Password, email and account deletion: rate limited like login,
    because each one checks the current password."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'auth'


class NotForDemoAccounts(SensitiveAccountView):
    """Email and password changes are off for demo accounts, so a demo can't
    be used to send email to someone else's address."""

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if request.user.is_authenticated and request.user.profile.is_demo:
            raise PermissionDenied('Demo accounts can\'t do this. Create your own free account to use it.')


class ChangePasswordView(NotForDemoAccounts):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        # Keeps this browser logged in; other sessions are signed out.
        update_session_auth_hash(request, request.user)
        return Response({'detail': 'Password changed.'})


class ChangeEmailView(NotForDemoAccounts):
    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data['email'] != request.user.email:
            request.user.email = serializer.validated_data['email']
            request.user.save(update_fields=['email'])
            # The new address hasn't been confirmed yet.
            request.user.profile.email_verified = False
            request.user.profile.save(update_fields=['email_verified'])
            emails.safely(emails.send_verification, request.user)
        return Response(me_payload(request.user))


class DeleteAccountView(SensitiveAccountView):
    def post(self, request):
        serializer = DeleteAccountSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        logout(request)
        # Classes, tasks, events, XP, sessions and badges all cascade.
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)



class PasswordResetRequestView(AnonymousAuthView):
    """Always answers the same way, so it can't be used to find out which
    emails have accounts."""

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(email__iexact=serializer.validated_data['email'], is_active=True).first()
        if user:
            emails.safely(emails.send_password_reset, user)  # same answer either way
        return Response({'detail': 'If an account uses that email, a reset link is on its way.'})


class PasswordResetConfirmView(AnonymousAuthView):
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']
        user.set_password(serializer.validated_data['new_password'])
        user.save(update_fields=['password'])  # also makes the link single-use
        # Following a link sent to this address proves the user owns it.
        if not user.profile.email_verified:
            user.profile.email_verified = True
            user.profile.save(update_fields=['email_verified'])
        return Response({'detail': 'Password changed. You can log in now.'})


@api_view(['POST'])
@permission_classes([AllowAny])
def verify_email(request):
    """Works logged in or out: the signed token says who and which address."""
    invalid = Response(
        {'detail': 'This link is invalid or has expired. You can send a new one from Settings.'},
        status=status.HTTP_400_BAD_REQUEST,
    )
    try:
        user_id, email = emails.read_verify_token(str(request.data.get('token', '')))
    except signing.BadSignature:
        return invalid
    user = User.objects.filter(pk=user_id, email__iexact=email).first()
    if user is None:
        return invalid  # account gone, or the email changed since the link was sent
    if not user.profile.email_verified:
        user.profile.email_verified = True
        user.profile.save(update_fields=['email_verified'])
    return Response({'detail': 'Email confirmed.', 'email': user.email})


class ResendVerificationView(NotForDemoAccounts):
    def post(self, request):
        if request.user.profile.email_verified:
            return Response({'detail': 'Your email is already confirmed.'})
        if not emails.safely(emails.send_verification, request.user):
            return Response(
                {'detail': "We couldn't send the email right now. Please try again later."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({'detail': f'We sent a new link to {request.user.email}.'})



class StartDemoView(AnonymousAuthView):
    """"Try the demo": creates a fresh demo account with sample data and logs
    the visitor in. Rate limited per IP like signup."""

    throttle_scope = 'demo'

    def post(self, request):
        tz_name = str(request.data.get('timezone', 'UTC'))[:64]
        user = demo.create_demo_user(tz_name)
        login(request, user)
        return Response(me_payload(user), status=status.HTTP_201_CREATED)



class ContactView(AnonymousAuthView):
    """The welcome page's contact form: works for anyone, logged in or not.
    Saved with Help-page reports (admin) and emailed to REPORTS_EMAIL."""

    throttle_scope = 'contact'

    def post(self, request):
        from planner.models import BugReport  # core imports planner lazily elsewhere too

        serializer = ContactSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        thanks = Response({'detail': "Thanks! Your message was sent. I'll reply by email."}, status=status.HTTP_201_CREATED)
        if data.get('website'):
            return thanks  # a bot filled the hidden field: pretend it worked, keep nothing
        report = BugReport.objects.create(
            user=request.user if request.user.is_authenticated else None,
            kind=BugReport.Kind.CONTACT,
            contact_name=data['name'],
            contact_email=data['email'].lower(),
            message=data['message'],
            page='Welcome page',
        )
        emails.notify_owner_of_report(report)
        return thanks



class DemoFeedbackView(APIView):
    """"Would you use this?" from the demo banner. Logged in (demo or real)."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'contact'

    def post(self, request):
        from planner.models import BugReport

        serializer = DemoFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = BugReport.objects.create(
            user=request.user,
            kind=BugReport.Kind.FEEDBACK,
            would_use=serializer.validated_data['would_use'],
            message=serializer.validated_data.get('comment', '').strip(),
            page='Demo',
        )
        emails.notify_owner_of_feedback(report)
        return Response({'detail': 'Thank you! Your feedback was sent.'}, status=status.HTTP_201_CREATED)
