import logging

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .tokens import email_verification_token


logger = logging.getLogger(__name__)


def send_verification_email(request, user):

    uid = urlsafe_base64_encode(force_bytes(user.pk))

    token = email_verification_token.make_token(user)

    path = reverse(
        "accounts:verify_email",
        kwargs={
            "uidb64": uid,
            "token": token
        }
    )

    verification_url = request.build_absolute_uri(path)

    try:
        send_mail(
            subject="Verify your Green Plant account",
            message=(
                "Welcome to Green Plant!\n\n"
                "Verify your email using the following link:\n"
                f"{verification_url}\n\n"
                "This link expires in one hour.\n"
                "If you did not request an account, ignore this email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False
        )

        return True

    except Exception:
        logger.warning("Verification email delivery failed.")
        return False