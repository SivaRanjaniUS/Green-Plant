from django.urls import path, reverse_lazy
from django.contrib.auth.views import LogoutView
from django.contrib.auth import views as auth_views

from . import views


app_name = "accounts"

urlpatterns = [

    path(
        "sign-in/",
        views.CustomerLoginView.as_view(),
        name="sign_in"
    ),

    path(
        "create-account/",
        views.create_account,
        name="create_account"
    ),

    path(
        "verify-email/<uidb64>/<token>/",
        views.verify_email,
        name="verify_email"
    ),

    path(
        "resend-verification/",
        views.resend_verification,
        name="resend_verification"
    ),

    path(
        "sign-in-success/",
        views.sign_in_success,
        name="sign_in_success"
    ),

    path(
    "sign-out/",
    auth_views.LogoutView.as_view(),
    name="sign_out"
),

        path(
    "forgot-password/",
    auth_views.PasswordResetView.as_view(
        template_name="accounts/auth.html",
        email_template_name="accounts/password_reset_email.txt",
        subject_template_name="accounts/password_reset_subject.txt",
        success_url=reverse_lazy("accounts:password_reset_done"),
        extra_context={
            "title": "FORGOT PASSWORD",
            "button_text": "SEND RESET LINK",
            "mode": "reset_request"
        }
    ),
    name="password_reset"
),

path(
    "password-reset/done/",
    auth_views.PasswordResetDoneView.as_view(
        template_name="accounts/auth.html",
        extra_context={
            "title": "CHECK YOUR EMAIL",
            "mode": "reset_done"
        }
    ),
    name="password_reset_done"
),

path(
    "reset/<uidb64>/<token>/",
    auth_views.PasswordResetConfirmView.as_view(
        template_name="accounts/auth.html",
        success_url=reverse_lazy("accounts:password_reset_complete"),
        extra_context={
            "title": "RESET PASSWORD",
            "button_text": "RESET PASSWORD",
            "mode": "reset_confirm"
        }
    ),
    name="password_reset_confirm"
),

path(
    "reset/complete/",
    auth_views.PasswordResetCompleteView.as_view(
        template_name="accounts/auth.html",
        extra_context={
            "title": "PASSWORD RESET SUCCESSFUL",
            "mode": "reset_complete"
        }
    ),
    name="password_reset_complete"
),
]

# Sessions 13-14: customer account pages
from .customer_urls import urlpatterns as customer_urlpatterns
urlpatterns += customer_urlpatterns
