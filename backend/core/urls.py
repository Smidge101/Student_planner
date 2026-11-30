from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check, name='health-check'),
    path('auth/csrf/', views.csrf, name='csrf'),
    path('auth/signup/', views.SignupView.as_view(), name='signup'),
    path('auth/login/', views.LoginView.as_view(), name='login'),
    path('auth/logout/', views.logout_view, name='logout'),
    path('auth/me/', views.me, name='me'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='change-password'),
    path('auth/change-email/', views.ChangeEmailView.as_view(), name='change-email'),
    path('auth/delete-account/', views.DeleteAccountView.as_view(), name='delete-account'),
]
