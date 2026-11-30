from django.contrib.auth import authenticate, get_user_model, login, logout, update_session_auth_hash
from django.db import transaction
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import (
    ChangeEmailSerializer,
    ChangePasswordSerializer,
    DeleteAccountSerializer,
    FullNameSerializer,
    LoginSerializer,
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


class ChangePasswordView(SensitiveAccountView):
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data['new_password'])
        request.user.save(update_fields=['password'])
        # Keeps this browser logged in; other sessions are signed out.
        update_session_auth_hash(request, request.user)
        return Response({'detail': 'Password changed.'})


class ChangeEmailView(SensitiveAccountView):
    def post(self, request):
        serializer = ChangeEmailSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        request.user.email = serializer.validated_data['email']
        request.user.save(update_fields=['email'])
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
