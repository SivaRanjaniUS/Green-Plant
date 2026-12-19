from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.customer_models import Address
from catalog.models import Category, Product, ProductType
from shopping.cart_models import CartItem
from .checkout_services import release_expired_orders, advance_fulfilment
from .order_models import InventoryMovement, Order, ShippingSettings, StockReservation


class CheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Hair care", slug="orders-hair")
        product_type = ProductType.objects.create(category=category, name="Oil", slug="orders-oil")
        cls.product = Product.objects.create(product_type=product_type, name="Herbal Oil", slug="orders-herbal-oil",
                                             sku="ORDER-001", price=Decimal("100.00"), stock_on_hand=10)
        cls.other_product = Product.objects.create(product_type=product_type, name="Second Oil", slug="orders-second-oil",
                                                   sku="ORDER-002", price=Decimal("200.00"), stock_on_hand=10)
        User = get_user_model()
        cls.user = User.objects.create_user(email="checkout@example.com", password="Test-password-42", email_verified_at=timezone.now())
        cls.other = User.objects.create_user(email="checkout-other@example.com", password="Test-password-42", email_verified_at=timezone.now())
        data = dict(full_name="Sample Customer", phone="9876543210", address_line1="Sample Street",
                    city="Bengaluru", state="Karnataka", postal_code="560001", is_default=True)
        cls.address = Address.objects.create(user=cls.user, **data)
        cls.other_address = Address.objects.create(user=cls.other, **data)
        cls.settings = ShippingSettings.objects.create(pk=1)
    
    def setUp(self):
        self.client.force_login(self.user)
    
    def add(self, quantity=2, product=None):
        return self.client.post(reverse("shopping:cart_add", args=[(product or self.product).pk]), {"quantity": quantity})
    
    def review(self, mode="cart"):
        return self.client.get(reverse("shopping:checkout") + ("?mode=buy-now" if mode == "buy-now" else ""))
    
    def payload(self, mode="cart", **overrides):
        response = self.review(mode)
        data = {"address": self.address.pk, "quote": response.context["form"]["quote"].value(), "alternative_phone": ""}
        data.update(overrides)
        return data
    
    def submit(self, data, mode="cart"):
        return self.client.post(reverse("shopping:checkout") + ("?mode=buy-now" if mode == "buy-now" else ""), data)
    
    def create(self):
        self.add()
        self.submit(self.payload())
        return Order.objects.get(user=self.user)

    def test_shipping_rules_and_admin_configuration(self):
        self.assertEqual(self.settings.charge_for(Decimal("499.00")), Decimal("50.00"))
        self.assertEqual(self.settings.charge_for(Decimal("499.01")), Decimal("0.00"))
        self.settings.standard_charge = Decimal("65.00")
        self.settings.save()
        self.add()
        self.assertEqual(self.review().context["total"], Decimal("265.00"))

    def test_checkout_reserves_but_does_not_deduct_stock(self):
        order = self.create()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)
        self.assertEqual(order.total, Decimal("250.00"))
        self.assertEqual(self.product.stock_on_hand, 10)
        self.assertEqual(self.product.reserved_quantity, 2)
        self.assertEqual(StockReservation.objects.get(item__order=order).quantity, 2)
        self.assertEqual(InventoryMovement.objects.filter(order=order, action="reserve").count(), 1)
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 2)

    def test_free_shipping_for_500(self):
        self.add(quantity=5)
        self.submit(self.payload())
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.shipping_amount, Decimal("0.00"))
        self.assertEqual(order.total, Decimal("500.00"))

    def test_other_users_address_rejected(self):
        self.add()
        response = self.submit(self.payload(address=self.other_address.pk))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.exists())

    def test_tampered_signed_quote_rejected(self):
        self.add()
        data = self.payload()
        data["quote"] += "invalid"
        self.submit(data)
        self.assertFalse(Order.objects.exists())

    def test_client_price_ignored(self):
        self.add()
        self.submit(self.payload(total="1", subtotal="1", shipping_amount="0"))
        self.assertEqual(Order.objects.get().total, Decimal("250.00"))

    def test_changed_price_requires_fresh_review(self):
        self.add()
        data = self.payload()
        Product.objects.filter(pk=self.product.pk).update(price=Decimal("150.00"))
        self.submit(data)
        self.assertFalse(Order.objects.exists())

    def test_insufficient_stock_after_review_rejected(self):
        self.add(quantity=5)
        data = self.payload()
        Product.objects.filter(pk=self.product.pk).update(stock_on_hand=3)
        self.submit(data)
        self.assertFalse(Order.objects.exists())

    def test_double_submit_has_one_order_and_reservation(self):
        self.add()
        data = self.payload()
        self.submit(data)
        self.submit(data)
        self.assertEqual(Order.objects.count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 2)

    def test_order_snapshot_survives_edits(self):
        order = self.create()
        Address.objects.filter(pk=self.address.pk).update(address_line1="New Street")
        Product.objects.filter(pk=self.product.pk).update(name="Renamed oil", price=Decimal("150.00"))
        self.assertEqual(order.shipping_address["address_line1"], "Sample Street")
        self.assertEqual(order.items.get().product_name, "Herbal Oil")
        self.assertEqual(order.items.get().unit_price, Decimal("100.00"))
        self.assertContains(self.client.get(reverse("orders:detail", args=[order.public_id])), order.order_number)

    def test_expired_reservation_released_once(self):
        order = self.create()
        Order.objects.filter(pk=order.pk).update(reserved_until=timezone.now()-timedelta(minutes=1))
        self.assertEqual(release_expired_orders(), 1)
        self.assertEqual(release_expired_orders(), 0)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.EXPIRED)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(self.product.stock_on_hand, 10)
        self.assertEqual(InventoryMovement.objects.filter(order=order, action="release").count(), 1)

    def test_started_payment_is_not_blindly_released(self):
        order = self.create()
        now = timezone.now()
        Order.objects.filter(pk=order.pk).update(payment_started_at=now, reserved_until=now-timedelta(minutes=1))
        self.assertEqual(release_expired_orders(), 0)
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 2)

    def test_order_visibility_is_owner_only(self):
        order = self.create()
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("orders:detail", args=[order.public_id])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("orders:list")), order.order_number)

    def test_buy_now_reserves_only_selected_product(self):
        self.add(product=self.other_product)
        self.client.post(reverse("shopping:buy_now", args=[self.product.pk]), {"quantity": 1})
        self.submit(self.payload(mode="buy-now"), mode="buy-now")
        order = Order.objects.get()
        self.assertEqual(order.source, Order.Source.BUY_NOW)
        self.assertEqual(order.items.get().product_id, self.product.pk)
        self.assertTrue(CartItem.objects.filter(cart__user=self.user, product=self.other_product).exists())
        self.assertFalse(CartItem.objects.filter(cart__user=self.user, product=self.product).exists())

    def test_address_added_from_checkout_returns_to_checkout(self):
        self.add()
        response = self.client.post(reverse("accounts:address_add") + "?checkout=cart", {
            "checkout_mode": "cart", "full_name": "Another address", "phone": "9876543210",
            "address_line1": "Another street", "city": "Bengaluru", "state": "Karnataka", "postal_code": "560002",
        })
        address = Address.objects.get(user=self.user, full_name="Another address")
        self.assertRedirects(response, reverse("shopping:checkout") + "?mode=cart&address=" + str(address.pk))

    def test_unpaid_order_cannot_be_marked_shipped(self):
        order = self.create()
        self.assertFalse(advance_fulfilment(order.pk, Order.Status.SHIPPED))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)
