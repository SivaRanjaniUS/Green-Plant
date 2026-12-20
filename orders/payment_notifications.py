"""Best-effort confirmation email AFTER the verified capture transaction commits."""
import logging
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from .payment_models import PaymentAttempt

logger = logging.getLogger(__name__)


def send_payment_confirmation(attempt_id):
    """Return True if already sent or accepted by the provider; never undo a payment."""
    try:
        with transaction.atomic():
            attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
            if attempt.confirmation_email_sent_at:
                return True
            order = attempt.order
            if attempt.state != PaymentAttempt.State.CAPTURED or not order.paid_at:
                return False
            body = (
                f"Thank you for your Green Plant demonstration order.\n\n"
                f"Order: {order.order_number}\n"
                f"Test payment amount: INR {order.total:.2f}\n"
                "Payment status: confirmed (sandbox).\n\n"
                "No real money was transferred. Sign in to Green Plant and open My Orders "
                "to review your order and download your test receipt.\n\n"
                "Green Plant"
            )
            sent = send_mail(f"Green Plant — Test payment confirmed: {order.order_number}",
                             body, settings.DEFAULT_FROM_EMAIL, [order.customer_email], fail_silently=False)
            if sent != 1:
                raise RuntimeError("Email backend did not accept confirmation")
            attempt.confirmation_email_sent_at = timezone.now()
            attempt.save(update_fields=["confirmation_email_sent_at", "updated_at"])
        return True
    except Exception as exc:
        logger.warning("Payment confirmation email failed for attempt %s (%s)", attempt_id, type(exc).__name__)
        return False
