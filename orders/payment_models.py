"""One gateway order per Green Plant order; no card information is stored."""
from django.db import models
from .order_models import Order


class PaymentAttempt(models.Model):
    class State(models.TextChoices):
        CREATING = "creating", "Creating gateway order"
        READY = "ready", "Awaiting payment"
        FAILED = "failed", "Last payment failed — retry available"
        UNCERTAIN = "uncertain", "Manual review required"
        CAPTURED = "captured", "Test payment captured"
        REVIEW = "review", "Captured payment needs review"

    order = models.OneToOneField(Order, on_delete=models.PROTECT, related_name="payment_attempt")
    gateway_order_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    gateway_payment_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    amount_paise = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3, default="INR")
    state = models.CharField(max_length=16, choices=State.choices, default=State.CREATING, db_index=True)
    method = models.CharField(max_length=24, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    confirmation_email_sent_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.order.order_number} — {self.get_state_display()}"


class GatewayPayment(models.Model):
    """Individual verified Razorpay payment; multiple payments can share one gateway order."""
    class Status(models.TextChoices):
        CREATED = "created", "Created"
        AUTHORIZED = "authorized", "Authorized"
        CAPTURED = "captured", "Captured"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    attempt = models.ForeignKey(PaymentAttempt, on_delete=models.PROTECT, related_name="transactions")
    gateway_payment_id = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=16, choices=Status.choices, db_index=True)
    amount_paise = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    method = models.CharField(max_length=24, blank=True)
    error_code = models.CharField(max_length=80, blank=True)
    error_reason = models.CharField(max_length=120, blank=True)
    provider_created_at = models.PositiveBigIntegerField(default=0)
    checked_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-provider_created_at", "-pk"]

    def __str__(self):
        return f"{self.gateway_payment_id} — {self.get_status_display()}"
