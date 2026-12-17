from django import forms
from django.contrib.auth.forms import (
    UserCreationForm,
    UserChangeForm,
    AuthenticationForm,
)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User


class CustomUserCreationForm(UserCreationForm):

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email",)


class CustomUserChangeForm(UserChangeForm):

    class Meta:
        model = User
        fields = "__all__"


class CustomerLoginForm(AuthenticationForm):

    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={
            "placeholder": "Email",
            "autocomplete": "username"
        })
    )

    password = forms.CharField(
        strip=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Password",
            "autocomplete": "current-password"
        })
    )

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)

        if not user.is_email_verified:
            raise ValidationError(
                "Please verify your email before signing in. "
                "To resend the verification link, open Create account."
            )


class CustomerRegistrationForm(forms.Form):

    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={
            "placeholder": "Email",
            "autocomplete": "email"
        })
    )

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Password",
            "autocomplete": "new-password"
        })
    )

    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "placeholder": "Confirm password",
            "autocomplete": "new-password"
        })
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean(self):
        cleaned_data = super().clean()

        email = cleaned_data.get("email")
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2:

            if password1 != password2:
                self.add_error(
                    "password2",
                    "Passwords do not match."
                )

            else:
                try:
                    validate_password(
                        password1,
                        user=User(email=email or "")
                    )

                except ValidationError as error:
                    self.add_error("password1", error)

        return cleaned_data


class EmailVerificationForm(forms.Form):

    password = forms.CharField(
        label="Confirm your account password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password"
        })
    )


class ResendVerificationForm(forms.Form):

    email = forms.EmailField(max_length=254)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()