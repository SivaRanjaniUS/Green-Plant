from decimal import Decimal
from django.contrib import admin
from .order_admin import ReadOnlyAdmin
from .payment_models import PaymentAttempt, GatewayPayment


@admin.register(PaymentAttempt)
class PaymentAttemptAdmin(ReadOnlyAdmin):
    list_display = ("order", "state", "amount_rupees", "method", "verified_at", "confirmation_email_sent_at")
    list_filter = ("state", "method", "created_at")
    search_fields = ("order__order_number", "gateway_order_id", "gateway_payment_id")
    list_select_related = ("order",)

    @admin.display(description="Amount (INR)", ordering="amount_paise")
    def amount_rupees(self, obj):
        return f"₹{Decimal(obj.amount_paise) / 100:,.2f}"


@admin.register(GatewayPayment)
class GatewayPaymentAdmin(ReadOnlyAdmin):
    list_display = ("gateway_payment_id", "order_number", "status", "amount_rupees", "method", "error_reason", "checked_at")
    list_filter = ("status", "method", "checked_at")
    search_fields = ("gateway_payment_id", "attempt__order__order_number", "attempt__gateway_order_id")
    list_select_related = ("attempt__order",)

    @admin.display(description="Order", ordering="attempt__order__order_number")
    def order_number(self, obj):
        return obj.attempt.order.order_number

    @admin.display(description="Amount (INR)", ordering="amount_paise")
    def amount_rupees(self, obj):
        return f"₹{Decimal(obj.amount_paise) / 100:,.2f}"
