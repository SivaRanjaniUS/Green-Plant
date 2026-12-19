from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.customer_models import Address
from catalog.models import Category, ProductType, Product
from shopping.cart_models import CartItem
from .order_models import Order, StockReservation, InventoryMovement


class CancelCheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Hair Care", slug="cancel-hair")
        product_type = ProductType.objects.create(category=category, name="Oil", slug="cancel-oil")
        cls.product = Product.objects.create(product_type=product_type, name="First Oil", slug="cancel-first",
                                             sku="CANCEL-1", price=Decimal("100.00"), stock_on_hand=10)
        cls.second = Product.objects.create(product_type=product_type, name="Second Oil", slug="cancel-second",
                                            sku="CANCEL-2", price=Decimal("150.00"), stock_on_hand=10)
        User = get_user_model()
        cls.user = User.objects.create_user(email="cancel@example.com", password="Test-password-42", email_verified_at=timezone.now())
        cls.other = User.objects.create_user(email="cancel-other@example.com", password="Test-password-42", email_verified_at=timezone.now())
        cls.address = Address.objects.create(user=cls.user, full_name="Sample Customer", phone="9876543210",
                    address_line1="Sample Street", city="Bengaluru", state="Karnataka", postal_code="560001", is_default=True)

    def setUp(self):
        self.client.force_login(self.user)

    def create_order(self, mode="cart"):
        action = "buy_now" if mode == "buy-now" else "cart_add"
        self.client.post(reverse("shopping:" + action, args=[self.product.pk]), {"quantity": 2})
        url = reverse("shopping:checkout") + ("?mode=buy-now" if mode == "buy-now" else "")
        review = self.client.get(url)
        self.client.post(url, {"address": self.address.pk, "quote": review.context["form"]["quote"].value()})
        return Order.objects.get(user=self.user)

    def test_cancel_releases_and_keeps_original_cart(self):
        order = self.create_order()
        url = reverse("orders:cancel_unpaid", args=[order.public_id])
        self.assertRedirects(self.client.post(url), reverse("orders:list"))
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(self.product.stock_on_hand, 10)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 2)
        self.assertEqual(StockReservation.objects.get(item__order=order).state, StockReservation.State.RELEASED)
        self.client.post(url)
        self.assertEqual(InventoryMovement.objects.filter(order=order, action="release").count(), 1)

    def test_other_customer_cannot_cancel(self):
        order = self.create_order()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("orders:cancel_unpaid", args=[order.public_id])).status_code, 404)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)

    def test_cancel_rejects_get(self):
        order = self.create_order()
        self.assertEqual(self.client.get(reverse("orders:cancel_unpaid", args=[order.public_id])).status_code, 405)

    def test_payment_started_blocks_cancellation(self):
        order = self.create_order()
        Order.objects.filter(pk=order.pk).update(payment_started_at=timezone.now())
        self.client.post(reverse("orders:cancel_unpaid", args=[order.public_id]))
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)
        self.assertEqual(self.product.reserved_quantity, 2)

    def test_paid_order_cannot_cancel(self):
        order = self.create_order()
        Order.objects.filter(pk=order.pk).update(status=Order.Status.PAID, paid_at=timezone.now())
        self.client.post(reverse("orders:cancel_unpaid", args=[order.public_id]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_cancel_previous_buy_now_resumes_new_selection(self):
        order = self.create_order(mode="buy-now")
        self.client.post(reverse("shopping:buy_now", args=[self.second.pk]), {"quantity": 1})
        url = reverse("shopping:checkout") + "?mode=buy-now"
        self.assertRedirects(self.client.get(url), reverse("orders:detail", args=[order.public_id]) + "?resume_checkout=1")
        response = self.client.post(reverse("orders:cancel_unpaid", args=[order.public_id]), {"resume_checkout": "1"}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["product"].pk for row in response.context["rows"]], [self.second.pk])
        self.assertEqual(Order.objects.count(), 1)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
