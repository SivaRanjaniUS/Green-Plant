"""Order snapshots, fulfilment and reservation records."""
from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Round


class ShippingSettings(models.Model):
    standard_label = models.CharField(max_length=100, default="Standard delivery")
    standard_charge = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("50.00"),
                                         validators=[MinValueValidator(Decimal("0.00"))])
    free_shipping_above = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("499.00"),
                                               validators=[MinValueValidator(Decimal("0.00"))])
    delivery_note = models.CharField(max_length=250, default="Delivery within India. Estimated dates may vary.")
    reservation_minutes = models.PositiveSmallIntegerField(default=20, validators=[MinValueValidator(5), MaxValueValidator(120)])

    class Meta:
        verbose_name_plural = "Shipping settings"
        constraints = [
            models.CheckConstraint(condition=Q(id=1), name="orders_one_shipping_settings"),
            models.CheckConstraint(condition=Q(standard_charge__gte=0, free_shipping_above__gte=0),
                                   name="orders_nonnegative_shipping"),
            models.CheckConstraint(condition=Q(reservation_minutes__gte=5, reservation_minutes__lte=120),
                                   name="orders_reservation_duration_valid"),
        ]

    @classmethod
    def current(cls):
        # No database write during GET. The seed command creates the editable row.
        return cls.objects.filter(pk=1).first() or cls(pk=1)

    def charge_for(self, subtotal):
        return Decimal("0.00") if subtotal > self.free_shipping_above else self.standard_charge

    def __str__(self):
        return "Shipping and reservation settings"


class Order(models.Model):
    class Status(models.TextChoices):
        AWAITING_PAYMENT = "awaiting_payment", "Awaiting payment"
        PAID = "paid", "Payment confirmed"
        PROCESSING = "processing", "Processing"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        EXPIRED = "expired", "Payment reservation expired"
        CANCELLED = "cancelled", "Cancelled (unpaid)"
        REVIEW = "review", "Payment under review"

    class Source(models.TextChoices):
        CART = "cart", "Cart"
        BUY_NOW = "buy-now", "Buy Now"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    public_id = models.UUIDField(default=uuid4, unique=True, editable=False)
    order_number = models.CharField(max_length=40, unique=True, editable=False)
    checkout_token = models.UUIDField(unique=True, editable=False)
    source = models.CharField(max_length=12, choices=Source.choices)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.AWAITING_PAYMENT, db_index=True)
    customer_email = models.EmailField()
    shipping_address = models.JSONField()
    alternative_phone = models.CharField(max_length=10, blank=True)
    shipping_label = models.CharField(max_length=100)
    subtotal = models.DecimalField(max_digits=18, decimal_places=2)
    shipping_amount = models.DecimalField(max_digits=18, decimal_places=2)
    total = models.DecimalField(max_digits=18, decimal_places=2)
    currency = models.CharField(max_length=3, default="INR", editable=False)
    reserved_until = models.DateTimeField(db_index=True)
    # Set before contacting the payment provider. Never blindly release these orders.
    payment_started_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(subtotal__gte=0, shipping_amount__gte=0, total__gte=0),
                                   name="orders_nonnegative_money"),
            models.CheckConstraint(condition=Q(total=Round(F("subtotal")+F("shipping_amount"), precision=2)),
                                   name="orders_total_matches_components"),
            models.UniqueConstraint(fields=["user", "source"], condition=Q(status="awaiting_payment"),
                                    name="orders_one_pending_per_source"),
        ]

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100)
    size_label = models.CharField(max_length=100, blank=True)
    unit_price = models.DecimalField(max_digits=14, decimal_places=2)
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=18, decimal_places=2)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.UniqueConstraint(fields=["order", "product"], name="orders_unique_order_product"),
            models.CheckConstraint(condition=Q(quantity__gte=1, quantity__lte=999, unit_price__gte=0),
                                   name="orders_valid_item"),
            models.CheckConstraint(condition=Q(line_total=Round(F("unit_price")*F("quantity"), precision=2)),
                                   name="orders_line_total_matches"),
        ]

    def __str__(self):
        return f"{self.product_name} × {self.quantity}"


class StockReservation(models.Model):
    class State(models.TextChoices):
        RESERVED = "reserved", "Reserved"
        RELEASED = "released", "Released"
        CONSUMED = "consumed", "Consumed"

    item = models.OneToOneField(OrderItem, on_delete=models.PROTECT, related_name="reservation")
    quantity = models.PositiveIntegerField()
    state = models.CharField(max_length=12, choices=State.choices, default=State.RESERVED)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name="orders_reservation_positive"),
        ]

    def __str__(self):
        return f"{self.item} — {self.state}"


class InventoryMovement(models.Model):
    class Action(models.TextChoices):
        RESERVE = "reserve", "Stock reserved"
        RELEASE = "release", "Reservation released"
        CONSUME = "consume", "Paid stock deducted"

    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT)
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="inventory_movements")
    action = models.CharField(max_length=12, choices=Action.choices)
    quantity = models.PositiveIntegerField()
    stock_after = models.PositiveIntegerField()
    reserved_after = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name="status_history")
    status = models.CharField(max_length=24, choices=Order.Status.choices)
    note = models.CharField(max_length=250, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["changed_at"]
