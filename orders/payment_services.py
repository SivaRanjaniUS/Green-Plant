"""Razorpay test-only adapter and atomic payment confirmation."""
import hashlib
import hmac
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from catalog.models import Product
from shopping.cart_models import CartItem
from .checkout_services import log_movement
from .order_models import Order, InventoryMovement, StockReservation, OrderStatusHistory
from .payment_models import PaymentAttempt, GatewayPayment
from .payment_notifications import send_payment_confirmation

logger = logging.getLogger(__name__)


class PaymentError(ValueError):
    pass


def test_keys():
    key_id = getattr(settings, "RAZORPAY_KEY_ID", "")
    secret = getattr(settings, "RAZORPAY_KEY_SECRET", "")
    if not key_id.startswith("rzp_test_") or not secret:
        raise PaymentError("Test payments are not configured. Please contact support.")
    return key_id, secret


def provider_client():
    import razorpay
    return razorpay.Client(auth=test_keys())


def amount_paise(order):
    return int(order.total * 100)


@transaction.atomic
def claim_attempt(order_id):
    order = Order.objects.select_for_update().get(pk=order_id)
    if order.status != Order.Status.AWAITING_PAYMENT or order.paid_at:
        raise PaymentError("This order is no longer awaiting payment.")
    attempt = PaymentAttempt.objects.filter(order=order).first()
    if attempt:
        if attempt.state in (PaymentAttempt.State.READY, PaymentAttempt.State.FAILED) and attempt.gateway_order_id:
            return attempt, False
        raise PaymentError("Payment is being prepared or needs review. Check payment status before paying again.")
    if order.payment_started_at or order.reserved_until <= timezone.now():
        raise PaymentError("This reservation has expired or needs review. Check your order status.")
    if order.currency != "INR" or amount_paise(order) < 100:
        raise PaymentError("The minimum online payment is INR 1.00.")
    attempt = PaymentAttempt.objects.create(order=order, amount_paise=amount_paise(order), currency=order.currency)
    # Commit the reservation lock before making an external network request.
    order.payment_started_at = timezone.now()
    order.save(update_fields=["payment_started_at", "updated_at"])
    return attempt, True


def prepare_payment(order_id):
    key_id, _ = test_keys()
    attempt, created = claim_attempt(order_id)
    if created:
        try:
            response = provider_client().order.create(data={
                "amount": attempt.amount_paise, "currency": attempt.currency,
                "receipt": attempt.order.order_number, "partial_payment": False,
            })
            if (not str(response.get("id", "")).startswith("order_")
                    or response.get("amount") != attempt.amount_paise
                    or response.get("currency") != attempt.currency
                    or response.get("receipt") != attempt.order.order_number):
                raise ValueError("Unexpected gateway response")
            PaymentAttempt.objects.filter(pk=attempt.pk, state=PaymentAttempt.State.CREATING).update(
                gateway_order_id=response["id"], state=PaymentAttempt.State.READY, updated_at=timezone.now())
        except Exception:
            # A network timeout may mean a gateway order exists. Never blindly recreate it.
            logger.warning("Razorpay order creation unresolved for local attempt %s", attempt.pk)
            PaymentAttempt.objects.filter(pk=attempt.pk, state=PaymentAttempt.State.CREATING).update(
                state=PaymentAttempt.State.UNCERTAIN, updated_at=timezone.now())
            raise PaymentError("Could not confirm gateway setup. Your order is unpaid; contact support before retrying.")
        attempt.refresh_from_db()
    else:
        # Check the same existing Razorpay order before allowing another attempt.
        # Never create a replacement gateway order for an unresolved payment.
        if reconcile(attempt):
            raise PaymentError("Payment already confirmed. Refresh this order to see your receipt.")
        attempt.refresh_from_db()
        if attempt.state not in (PaymentAttempt.State.READY, PaymentAttempt.State.FAILED):
            raise PaymentError("This payment is under review. Do not try again yet.")
        if attempt.transactions.filter(status=GatewayPayment.Status.AUTHORIZED).exists():
            raise PaymentError("Payment is authorized and awaiting capture. Check the status again later.")
    return {
        "key": key_id, "amount": attempt.amount_paise, "currency": attempt.currency,
        "order_id": attempt.gateway_order_id, "name": "Green Plant",
        "description": attempt.order.order_number,
        "theme": {"color": "#076807"},
    }


def verify_checkout_signature(attempt, gateway_order_id, payment_id, signature):
    _, secret = test_keys()
    if (not attempt.gateway_order_id or gateway_order_id != attempt.gateway_order_id
            or not payment_id.startswith("pay_") or len(payment_id) > 100 or len(signature) != 64):
        raise PaymentError("Invalid payment confirmation.")
    # Use the gateway order ID saved in our database, not the browser's supplied value.
    expected = hmac.new(secret.encode(), f"{attempt.gateway_order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise PaymentError("Payment signature verification failed.")


def fetch_payment(payment_id):
    try:
        return provider_client().payment.fetch(payment_id)
    except Exception as exc:
        raise PaymentError("Unable to check the gateway right now. Please check payment status again.") from exc


def validate_payment(attempt, payment):
    if (not isinstance(payment, dict) or not isinstance(payment.get("id"), str)
            or not payment["id"].startswith("pay_") or len(payment["id"]) > 100
            or not attempt.gateway_order_id or payment.get("order_id") != attempt.gateway_order_id
            or payment.get("amount") != attempt.amount_paise or payment.get("currency") != attempt.currency):
        raise PaymentError("Payment details do not match this order.")
    if payment.get("status") not in GatewayPayment.Status.values:
        raise PaymentError("Unexpected payment state from the gateway.")


def validate_capture(attempt, payment):
    validate_payment(attempt, payment)
    return payment.get("status") == "captured" and payment.get("captured") is True


@transaction.atomic
def record_gateway_payment(attempt_id, payment):
    """Persist a provider-verified status, not the browser's claimed outcome."""
    attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
    validate_payment(attempt, payment)
    status = payment["status"]
    # Avoid overwriting a later state with an earlier API response.
    record = GatewayPayment.objects.filter(gateway_payment_id=payment["id"]).first()
    if record and record.attempt_id != attempt.pk:
        raise PaymentError("Payment is associated with a different order.")
    if record and (record.status == GatewayPayment.Status.REFUNDED
            or (record.status == GatewayPayment.Status.CAPTURED and status != GatewayPayment.Status.REFUNDED)
            or (record.status != GatewayPayment.Status.CREATED and status == GatewayPayment.Status.CREATED)
            or (record.status == GatewayPayment.Status.AUTHORIZED and status == GatewayPayment.Status.FAILED)):
        return record
    created = payment.get("created_at")
    created = created if isinstance(created, int) and created >= 0 else 0
    record, _ = GatewayPayment.objects.update_or_create(gateway_payment_id=payment["id"], defaults={
        "attempt": attempt, "status": status, "amount_paise": attempt.amount_paise, "currency": attempt.currency,
        "method": str(payment.get("method") or "")[:24],
        "error_code": str(payment.get("error_code") or "")[:80],
        "error_reason": str(payment.get("error_reason") or "")[:120],
        "provider_created_at": created,
    })
    # The order itself remains awaiting payment, so a failed transaction can be retried.
    if attempt.state in (PaymentAttempt.State.READY, PaymentAttempt.State.FAILED):
        latest = attempt.transactions.first()
        authorized = attempt.transactions.filter(status=GatewayPayment.Status.AUTHORIZED).exists()
        new_state = PaymentAttempt.State.FAILED if latest and latest.status == GatewayPayment.Status.FAILED and not authorized else PaymentAttempt.State.READY
        if attempt.state != new_state:
            attempt.state = new_state
            attempt.save(update_fields=["state", "updated_at"])
    return record


@transaction.atomic
def confirm_capture(attempt_id, payment):
    initial = PaymentAttempt.objects.select_related("order").get(pk=attempt_id)
    # Same lock ordering as cart checkout: user, order, then products.
    get_user_model().objects.select_for_update().get(pk=initial.order.user_id)
    order = Order.objects.select_for_update().get(pk=initial.order_id)
    attempt = PaymentAttempt.objects.select_for_update().get(pk=attempt_id)
    if not validate_capture(attempt, payment):
        record_gateway_payment(attempt.pk, payment)
        return False
    record_gateway_payment(attempt.pk, payment)
    if attempt.state == PaymentAttempt.State.CAPTURED:
        if attempt.gateway_payment_id != payment["id"]:
            raise PaymentError("Unexpected additional payment; contact support.")
        return True
    if attempt.state == PaymentAttempt.State.REVIEW:
        return False
    if PaymentAttempt.objects.filter(gateway_payment_id=payment["id"]).exclude(pk=attempt.pk).exists():
        raise PaymentError("This payment belongs to another order.")
    reservations = list(StockReservation.objects.filter(item__order=order).select_related("item").order_by("item__product_id"))
    products = {p.pk: p for p in Product.objects.filter(pk__in=[r.item.product_id for r in reservations]).order_by("pk").select_for_update()}
    now = timezone.now()
    valid = (order.status == Order.Status.AWAITING_PAYMENT and not order.paid_at
             and order.payment_started_at is not None and order.currency == attempt.currency
             and amount_paise(order) == attempt.amount_paise
             and bool(reservations) and len(reservations) == order.items.count())
    for reservation in reservations:
        product = products[reservation.item.product_id]
        valid = (valid and reservation.quantity == reservation.item.quantity
                 and reservation.state == StockReservation.State.RESERVED
                 and product.reserved_quantity >= reservation.quantity
                 and product.stock_on_hand >= reservation.quantity)
    attempt.gateway_payment_id = payment["id"]
    attempt.method = str(payment.get("method", ""))[:24]
    attempt.verified_at = now
    if not valid:
        # Record the captured payment but do not improperly fulfil it.
        attempt.state = PaymentAttempt.State.REVIEW
        attempt.save(update_fields=["gateway_payment_id", "method", "verified_at", "state", "updated_at"])
        if not order.paid_at:
            order.status = Order.Status.REVIEW
            order.save(update_fields=["status", "updated_at"])
            OrderStatusHistory.objects.create(order=order, status=order.status, note="Captured test payment requires inventory review.")
        return False
    for reservation in reservations:
        product = products[reservation.item.product_id]
        product.stock_on_hand -= reservation.quantity
        product.reserved_quantity -= reservation.quantity
        product.save(update_fields=["stock_on_hand", "reserved_quantity"])
        reservation.state = StockReservation.State.CONSUMED
        reservation.resolved_at = now
        reservation.save(update_fields=["state", "resolved_at"])
        log_movement(order, product, InventoryMovement.Action.CONSUME, reservation.quantity)
        if order.source == Order.Source.CART:
            cart_item = CartItem.objects.filter(cart__user_id=order.user_id, product=product).first()
            if cart_item:
                if cart_item.quantity <= reservation.quantity:
                    cart_item.delete()
                else:
                    cart_item.quantity -= reservation.quantity
                    cart_item.save(update_fields=["quantity", "updated_at"])
    attempt.state = PaymentAttempt.State.CAPTURED
    attempt.save(update_fields=["gateway_payment_id", "method", "verified_at", "state", "updated_at"])
    order.status = Order.Status.PAID
    order.paid_at = now
    order.save(update_fields=["status", "paid_at", "updated_at"])
    OrderStatusHistory.objects.create(order=order, status=order.status, note="Razorpay test payment verified and stock consumed.")
    # Email is attempted only after the verified payment and inventory commit.
    transaction.on_commit(lambda attempt_id=attempt.pk: send_payment_confirmation(attempt_id), robust=True)
    return True


def verify_callback(attempt, gateway_order_id, payment_id, signature):
    verify_checkout_signature(attempt, gateway_order_id, payment_id, signature)
    payment = fetch_payment(payment_id)
    if payment.get("id") != payment_id:
        raise PaymentError("The gateway returned an unexpected payment.")
    return confirm_capture(attempt.pk, payment)


def reconcile(attempt, refresh=False):
    if attempt.state == PaymentAttempt.State.CAPTURED and not refresh:
        return True
    if not attempt.gateway_order_id:
        raise PaymentError("Gateway setup needs administrator review before payment can continue.")
    try:
        response = provider_client().order.payments(attempt.gateway_order_id)
    except Exception as exc:
        raise PaymentError("Unable to check payment status. Please try again.") from exc
    if not isinstance(response, dict) or not isinstance(response.get("items"), list):
        raise PaymentError("Unexpected response when checking the gateway. Please try again.")
    captured = []
    for payment in response["items"]:
        validate_payment(attempt, payment)
        if validate_capture(attempt, payment):
            captured.append(payment)
        else:
            record_gateway_payment(attempt.pk, payment)
    for payment in captured:
        if confirm_capture(attempt.pk, payment):
            return True
    attempt.refresh_from_db()
    return attempt.state == PaymentAttempt.State.CAPTURED
