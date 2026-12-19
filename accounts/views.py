from urllib.parse import urlencode, urlsplit

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import IntegrityError, transaction
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import (
    urlsafe_base64_decode,
    url_has_allowed_host_and_scheme,
)
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters

from .models import User
from .forms import (
    CustomerLoginForm,
    CustomerRegistrationForm,
    EmailVerificationForm,
    ResendVerificationForm,
)
from .services import send_verification_email
from .tokens import email_verification_token


def safe_next(request):

    destination = request.POST.get(
        "next",
        request.GET.get("next", "")
    )

    if url_has_allowed_host_and_scheme(
        destination,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return destination

    return ""


def redirect_to_sign_in(destination=""):

    url = reverse("accounts:sign_in")

    if destination:
        url += "?" + urlencode({"next": destination})

    return redirect(url)


class CustomerLoginView(LoginView):

    template_name = "accounts/auth.html"

    authentication_form = CustomerLoginForm

    redirect_authenticated_user = True

    extra_context = {
        "title": "SIGN IN",
        "button_text": "SIGN IN",
        "mode": "sign_in",
    }

    def get_redirect_url(self):

        destination = super().get_redirect_url()

        if urlsplit(destination).path == reverse("accounts:sign_in"):
            return ""

        return destination

    def form_valid(self, form):

        response = super().form_valid(form)

        self.request.session.pop("auth_next", None)
        from shopping.services import merge_guest_shopping
        merge_guest_shopping(self.request)

        messages.success(
            self.request,
            "Signed in successfully."
        )

        return response


@sensitive_post_parameters()
@never_cache
def create_account(request):

    form = CustomerRegistrationForm(request.POST or None)
    destination = safe_next(request)

    if request.method == "POST" and form.is_valid():

        email = form.cleaned_data["email"]
        password = form.cleaned_data["password1"]

        try:
            with transaction.atomic():

                user = User.objects.create_user(
                    email=email,
                    password=password
                )

        except IntegrityError:

            if not User.objects.filter(email__iexact=email).exists():
                raise

            user = None

        if user is not None:
            send_verification_email(request, user)

        request.session["auth_next"] = destination

        messages.info(
            request,
            "If registration is available, verification instructions "
            "will be sent to your email. You can also resend the link."
        )

        return redirect_to_sign_in(destination)

    return render(request, "accounts/auth.html", {
        "title": "CREATE ACCOUNT",
        "button_text": "CREATE ACCOUNT",
        "form": form,
        "mode": "register",
        "next": destination
    })


def get_verification_user(uidb64, token, lock=False):

    try:
        uid = force_str(urlsafe_base64_decode(uidb64))

        users = User.objects.all()

        if lock:
            users = users.select_for_update()

        user = users.get(pk=uid)

    except (ValueError, TypeError, OverflowError, User.DoesNotExist):
        return None

    if (
        user.is_active
        and not user.is_email_verified
        and email_verification_token.check_token(user, token)
    ):
        return user

    return None


@sensitive_post_parameters()
@never_cache
def verify_email(request, uidb64, token):

    user = get_verification_user(uidb64, token)

    if user is None:
        messages.error(request, "Verification link is invalid or expired.")
        return redirect("accounts:sign_in")

    form = EmailVerificationForm(request.POST or None)

    if request.method == "POST" and form.is_valid():

        with transaction.atomic():

            user = get_verification_user(uidb64, token, lock=True)

            if user is None:
                messages.error(
                    request,
                    "Verification link is invalid or expired."
                )
                return redirect("accounts:sign_in")

            if user.check_password(form.cleaned_data["password"]):

                user.email_verified_at = timezone.now()

                user.save(update_fields=["email_verified_at"])

                messages.success(
                    request,
                    "Email verified successfully. Please sign in."
                )

                destination = request.session.pop("auth_next", "")

                return redirect_to_sign_in(destination)

            form.add_error("password", "Incorrect password.")

    return render(request, "accounts/auth.html", {
        "title": "VERIFY EMAIL",
        "button_text": "VERIFY EMAIL",
        "form": form,
        "mode": "verify"
    })


@never_cache
def resend_verification(request):

    form = ResendVerificationForm(request.POST or None)
    destination = safe_next(request)

    if request.method == "POST" and form.is_valid():

        email = form.cleaned_data["email"]

        user = User.objects.filter(
            email__iexact=email,
            is_active=True,
            email_verified_at__isnull=True
        ).first()

        if user:
            send_verification_email(request, user)

        request.session["auth_next"] = destination

        messages.info(
            request,
            "If the account is eligible, a verification link "
            "will be sent to your email."
        )

        return redirect_to_sign_in(destination)

    return render(request, "accounts/auth.html", {
        "title": "RESEND VERIFICATION",
        "button_text": "SEND VERIFICATION LINK",
        "form": form,
        "mode": "resend",
        "next": destination
    })


@login_required
@never_cache
def sign_in_success(request):

    if not request.user.is_email_verified:

        messages.error(request, "Please verify your email.")

        return redirect("accounts:sign_in")

    return render(request, "accounts/auth.html", {
        "title": "SIGN IN SUCCESSFULLY",
        "mode": "success"
    })