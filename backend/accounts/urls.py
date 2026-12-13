from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("oauth/google/", views.GoogleLoginView.as_view(), name="oauth-google"),
    path("oauth/github/", views.GitHubLoginView.as_view(), name="oauth-github"),
    path("2fa/", views.TwoFactorStatusView.as_view(), name="two-factor"),
    path("2fa/verify/", views.TwoFactorVerifyView.as_view(), name="two-factor-verify"),
    path("2fa/setup/", views.TwoFactorSetupView.as_view(), name="two-factor-setup"),
    path("2fa/enable/", views.TwoFactorEnableView.as_view(), name="two-factor-enable"),
    path("2fa/disable/", views.TwoFactorDisableView.as_view(), name="two-factor-disable"),
    path("2fa/recovery-codes/", views.TwoFactorRecoveryView.as_view(), name="two-factor-recovery"),
    path("password-reset/", views.PasswordResetRequestView.as_view(), name="password-reset"),
    path("password-reset/confirm/", views.PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/export/", views.ExportView.as_view(), name="me-export"),
]
