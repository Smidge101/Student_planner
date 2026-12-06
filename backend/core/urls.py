from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check, name='health-check'),
    path('auth/csrf/', views.csrf, name='csrf'),
    path('auth/signup/', views.SignupView.as_view(), name='signup'),
    path('auth/login/', views.LoginView.as_view(), name='login'),
    path('auth/demo/', views.StartDemoView.as_view(), name='start-demo'),
    path('contact/', views.ContactView.as_view(), name='contact'),
    path('feedback/', views.DemoFeedbackView.as_view(), name='demo-feedback'),
    path('auth/logout/', views.logout_view, name='logout'),
    path('auth/me/', views.me, name='me'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    path('auth/change-email/', views.ChangeEmailView.as_view(), name='change-email'),
    path('auth/delete-account/', views.DeleteAccountView.as_view(), name='delete-account'),
    path('auth/password-reset/', views.PasswordResetRequestView.as_view(), name='password-reset'),
    path('auth/password-reset/confirm/', views.PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('auth/verify-email/', views.verify_email, name='verify-email'),
    path('auth/resend-verification/', views.ResendVerificationView.as_view(), name='resend-verification'),
]
