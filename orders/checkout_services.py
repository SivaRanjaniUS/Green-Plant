"""Trusted prices, idempotent checkout and transactional stock reservation."""
from datetime import timedelta
from uuid import UUID, uuid4

from django.contrib.auth import get_user_model
from django.core import signing
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.customer_models import Address
from catalog.models import Product
from shopping import services as shopping
from .order_models import (
    InventoryMovement, Order, OrderItem, OrderStatusHistory, ShippingSettings, StockReservation,
)

QUOTE_SALT = "greenplant.checkout.v1"
QUOTE_MAX_AGE = 30 * 60


class CheckoutError(ValueError):
    pass


def checkout_url(mode):
    return reverse("shopping:checkout") + ("?mode=buy-now" if mode == "buy-now" else "")


def mode_of(request):
    return Order.Source.BUY_NOW if request.GET.get("mode") == "buy-now" else Order.Source.CART


def totals(rows, settings):
    subtotal = shopping.cart_total(rows)
    shipping_amount = settings.charge_for(subtotal)
    return subtotal, shipping_amount, subtotal + shipping_amount


def quote_summary(rows, settings):
    subtotal, shipping_amount, total = totals(rows, settings)
    return {
        "lines": sorted([[row["product"].pk, row["quantity"], format(row["product"].current_price, ".2f")]
                         for row in rows], key=lambda line: line[0]),
        "subtotal": format(subtotal, ".2f"),
        "shipping": format(shipping_amount, ".2f"),
        "total": format(total, ".2f"),
        "shipping_label": settings.standard_label,
    }


def issue_quote(user, mode, rows, settings):
    return signing.dumps({"user": user.pk, "mode": mode, "token": str(uuid4()),
                          "summary": quote_summary(rows, settings)}, salt=QUOTE_SALT)


def decode_quote(user, mode, signed_quote):
    try:
        payload = signing.loads(signed_quote, salt=QUOTE_SALT, max_age=QUOTE_MAX_AGE)
        if payload["user"] != user.pk or payload["mode"] != mode:
            raise CheckoutError("This checkout belongs to another session. Please review your products.")
        token = UUID(payload["token"])
        return token, payload["summary"]
    except (signing.BadSignature, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise CheckoutError("Your checkout has expired or changed. Please review and try again.") from exc


def snapshot_address(address):
    return {field: getattr(address, field) for field in (
        "full_name", "phone", "address_line1", "address_line2", "city", "state", "postal_code", "country",
    )}


def pending_order(user, mode):
    return Order.objects.filter(user=user, source=mode, status=Order.Status.AWAITING_PAYMENT).first()


def log_movement(order, product, action, quantity):
    InventoryMovement.objects.create(product=product, order=order, action=action, quantity=quantity,
                                     stock_after=product.stock_on_hand, reserved_after=product.reserved_quantity)


@transaction.atomic
def create_order(request, mode, signed_quote, address_id, alternative_phone=""):
    token, expected = decode_quote(request.user, mode, signed_quote)
    # Every account cart/address writer locks the user first.
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    existing = Order.objects.filter(user=request.user, checkout_token=token).first()
    if existing:
        return existing, False
    existing = pending_order(request.user, mode)
    if existing:
        return existing, False

    address = Address.objects.filter(pk=address_id, user=request.user, country="India").first()
    if not address:
        raise CheckoutError("Select a valid delivery address from your account.")

    selected = shopping.checkout_rows(request, mode)
    if not selected:
        raise CheckoutError("Your checkout is empty.")
    # Lock actual product rows in consistent order. SQLite is only our unit-test DB.
    ids = [row["product"].pk for row in selected]
    products = {p.pk: p for p in Product.objects.select_related(
        "product_type", "product_type__category"
    ).filter(pk__in=ids).order_by("pk").select_for_update(of=("self",))}
    if len(products) != len(ids):
        raise CheckoutError("A selected product is no longer available.")
    rows = [shopping.make_row(products[row["product"].pk], row["quantity"]) for row in selected]
    if not all(row["valid"] for row in rows):
        raise CheckoutError("Stock has changed. Review available quantities before proceeding.")

    settings = ShippingSettings.current()
    if quote_summary(rows, settings) != expected:
        raise CheckoutError("Your products, prices or shipping charges have changed. Review the updated total.")
    subtotal, shipping_amount, total = totals(rows, settings)
    if total <= 0:
        raise CheckoutError("This order cannot be processed through online payment.")
    public_id = uuid4()
    order = Order.objects.create(
        user=request.user, public_id=public_id, order_number="GP-" + timezone.localdate().strftime("%y%m%d") + "-" + public_id.hex[:16].upper(),
        checkout_token=token, source=mode, customer_email=request.user.email,
        shipping_address=snapshot_address(address), alternative_phone=alternative_phone,
        shipping_label=settings.standard_label, subtotal=subtotal, shipping_amount=shipping_amount,
        total=total, reserved_until=timezone.now() + timedelta(minutes=settings.reservation_minutes)
    )
    for row in rows:
        product, quantity = row["product"], row["quantity"]
        item = OrderItem.objects.create(order=order, product=product, product_name=product.name,
                                        sku=product.sku, size_label=product.size_label,
                                        unit_price=product.current_price, quantity=quantity, line_total=row["line_total"])
        product.reserved_quantity += quantity
        product.save(update_fields=["reserved_quantity"])
        StockReservation.objects.create(item=item, quantity=quantity)
        log_movement(order, product, InventoryMovement.Action.RESERVE, quantity)
    OrderStatusHistory.objects.create(order=order, status=order.status, note="Order created and inventory reserved.")
    # The cart is deliberately retained until confirmed payment.
    return order, True


def _release_locked_reservations(order, now, status, note):
    """Caller holds the order row lock inside a transaction."""
    reservations = list(StockReservation.objects.filter(item__order=order, state=StockReservation.State.RESERVED)
                        .select_related("item").order_by("item__product_id"))
    products = {p.pk: p for p in Product.objects.filter(
        pk__in=[r.item.product_id for r in reservations]
    ).order_by("pk").select_for_update()}
    for reservation in reservations:
        product = products[reservation.item.product_id]
        if product.reserved_quantity < reservation.quantity:
            raise CheckoutError("Reservation balance is inconsistent; administrator review required.")
        product.reserved_quantity -= reservation.quantity
        product.save(update_fields=["reserved_quantity"])
        reservation.state = StockReservation.State.RELEASED
        reservation.resolved_at = now
        reservation.save(update_fields=["state", "resolved_at"])
        log_movement(order, product, InventoryMovement.Action.RELEASE, reservation.quantity)
    order.status = status
    order.save(update_fields=["status", "updated_at"])
    OrderStatusHistory.objects.create(order=order, status=order.status, note=note)
    return True


@transaction.atomic
def expire_unstarted_order(order_id):
    """Release only expired reservations for which no payment has been initiated."""
    order = Order.objects.select_for_update().filter(pk=order_id).first()
    now = timezone.now()
    if (not order or order.status != Order.Status.AWAITING_PAYMENT
            or order.payment_started_at is not None or order.paid_at is not None
            or order.reserved_until > now):
        return False
    return _release_locked_reservations(order, now, Order.Status.EXPIRED, "Unstarted payment reservation expired.")


@transaction.atomic
def cancel_unstarted_order(order_id, user):
    """Cancel only the customer's own pending order before payment has begun."""
    order = Order.objects.select_for_update().filter(pk=order_id, user=user).first()
    if (not order or order.status != Order.Status.AWAITING_PAYMENT
            or order.payment_started_at is not None or order.paid_at is not None):
        return False
    return _release_locked_reservations(order, timezone.now(), Order.Status.CANCELLED,
                                        "Customer cancelled before initiating payment.")


def release_expired_orders(limit=100):
    ids = list(Order.objects.filter(status=Order.Status.AWAITING_PAYMENT, payment_started_at__isnull=True,
                                    reserved_until__lte=timezone.now()).order_by("reserved_until")
               .values_list("pk", flat=True)[:limit])
    return sum(expire_unstarted_order(pk) for pk in ids)


@transaction.atomic
def advance_fulfilment(order_id, target):
    order = Order.objects.select_for_update().get(pk=order_id)
    allowed = {Order.Status.PAID: Order.Status.PROCESSING,
               Order.Status.PROCESSING: Order.Status.SHIPPED,
               Order.Status.SHIPPED: Order.Status.DELIVERED}
    if allowed.get(order.status) != target or order.paid_at is None:
        return False
    order.status = target
    order.save(update_fields=["status", "updated_at"])
    OrderStatusHistory.objects.create(order=order, status=target, note="Updated by authorized staff.")
    return True
