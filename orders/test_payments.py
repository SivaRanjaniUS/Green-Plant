from decimal import Decimal
from unittest.mock import patch
import hashlib
import hmac
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from accounts.customer_models import Address
from catalog.models import Category, ProductType, Product
from shopping.cart_models import CartItem
from .order_models import Order, StockReservation, InventoryMovement
from .payment_models import PaymentAttempt, GatewayPayment
from . import payment_services as service


@override_settings(RAZORPAY_KEY_ID="rzp_test_example", RAZORPAY_KEY_SECRET="test-secret", RAZORPAY_WEBHOOK_SECRET="test-webhook")
class PaymentTests(TestCase):
    def test_payment_confirmation_email_once_after_commit(self):
        from django.core import mail
        from django.test import override_settings
        with override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            order = self.create_order()
            self.begin(order)
            self.capture(order)
            with self.captureOnCommitCallbacks(execute=True):
                self.callback(order)
            attempt = PaymentAttempt.objects.get(order=order)
            self.assertIsNotNone(attempt.confirmation_email_sent_at)
            self.assertEqual(len(mail.outbox), 1)
            self.assertEqual(mail.outbox[0].to, [order.customer_email])
            with self.captureOnCommitCallbacks(execute=True):
                self.callback(order)
            self.assertEqual(len(mail.outbox), 1)

    def test_email_failure_leaves_paid_order_intact(self):
        order = self.create_order()
        self.begin(order)
        self.capture(order)
        with patch("orders.payment_notifications.send_mail", side_effect=RuntimeError("test failure")):
            with self.captureOnCommitCallbacks(execute=True):
                self.callback(order)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertIsNone(PaymentAttempt.objects.get(order=order).confirmation_email_sent_at)

    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Hair Care", slug="payment-hair")
        kind = ProductType.objects.create(category=category, name="Oil", slug="payment-oil")
        cls.product = Product.objects.create(product_type=kind, name="Sample Oil", slug="payment-product",
              sku="TEST-PAY-1", price=Decimal("100.00"), stock_on_hand=10)
        User = get_user_model()
        cls.user = User.objects.create_user(email="pay@example.com", password="Test-password-42", email_verified_at=timezone.now())
        cls.other = User.objects.create_user(email="pay-other@example.com", password="Test-password-42", email_verified_at=timezone.now())
        cls.address = Address.objects.create(user=cls.user, full_name="Sample Customer", phone="9876543210",
            address_line1="Sample Street", city="Bengaluru", state="Karnataka", postal_code="560001", is_default=True)

    def setUp(self):
        self.client.force_login(self.user)
        self.mock = patch("orders.payment_services.provider_client").start()
        self.addCleanup(patch.stopall)
        self.gateway = self.mock.return_value
        self.gateway.order.payments.return_value = {"items": []}

    def create_order(self, mode="cart"):
        self.client.post(reverse("shopping:" + ("cart_add" if mode == "cart" else "buy_now"), args=[self.product.pk]), {"quantity": 2})
        url = reverse("shopping:checkout") + ("?mode=buy-now" if mode == "buy-now" else "")
        review = self.client.get(url)
        self.client.post(url, {"address": self.address.pk, "quote": review.context["form"]["quote"].value()})
        order = Order.objects.get(user=self.user)
        self.gateway.order.create.return_value = {"id": "order_sample", "amount": int(order.total*100),
                                                  "currency": "INR", "receipt": order.order_number}
        return order

    def begin(self, order):
        return self.client.post(reverse("orders:payment_start", args=[order.public_id]))

    def capture(self, order, **changes):
        data = {"id": "pay_sample", "order_id": "order_sample", "amount": int(order.total * 100),
                "currency": "INR", "status": "captured", "captured": True, "method": "card"}
        data.update(changes)
        self.gateway.payment.fetch.return_value = data
        return data

    def callback(self, order, signature=None):
        signature = signature if signature is not None else hmac.new(
            b"test-secret", b"order_sample|pay_sample", hashlib.sha256).hexdigest()
        return self.client.post(reverse("orders:payment_confirm", args=[order.public_id]), {
            "razorpay_order_id": "order_sample", "razorpay_payment_id": "pay_sample", "razorpay_signature": signature})

    def test_new_gateway_order_uses_server_total_and_reuses_gateway_id(self):
        order = self.create_order()
        first = self.begin(order)
        second = self.begin(order)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.json()["amount"], int(order.total * 100))
        self.assertEqual(second.json()["order_id"], "order_sample")
        self.gateway.order.create.assert_called_once()
        self.assertNotIn("test-secret", first.content.decode())
        order.refresh_from_db()
        self.assertIsNotNone(order.payment_started_at)

    def test_success_consumes_stock_and_cart_once(self):
        order = self.create_order()
        self.begin(order)
        self.capture(order)
        self.callback(order)
        self.callback(order)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(self.product.stock_on_hand, 8)
        self.assertEqual(self.product.reserved_quantity, 0)
        self.assertFalse(CartItem.objects.filter(cart__user=self.user).exists())
        self.assertEqual(StockReservation.objects.get(item__order=order).state, StockReservation.State.CONSUMED)
        self.assertEqual(InventoryMovement.objects.filter(order=order, action="consume").count(), 1)

    def test_signature_rejection(self):
        order = self.create_order()
        self.begin(order)
        self.capture(order)
        self.callback(order, "0"*64)
        self.gateway.payment.fetch.assert_not_called()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)

    def test_wrong_amount_cannot_confirm(self):
        order = self.create_order()
        self.begin(order)
        self.capture(order, amount=1)
        self.callback(order)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)
        self.assertEqual(self.product.stock_on_hand, 10)

    def test_authorized_not_captured_cannot_confirm(self):
        order = self.create_order()
        self.begin(order)
        self.capture(order, status="authorized", captured=False)
        self.callback(order)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)

    def test_reconciliation_without_browser_callback(self):
        order = self.create_order()
        self.begin(order)
        self.gateway.order.payments.return_value = {"items": [self.capture(order)]}
        self.client.post(reverse("orders:payment_check", args=[order.public_id]))
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)

    def test_buy_now_keeps_existing_cart(self):
        order = self.create_order(mode="buy-now")
        self.client.post(reverse("shopping:cart_add", args=[self.product.pk]), {"quantity": 1})
        self.begin(order)
        self.capture(order)
        self.callback(order)
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 1)

    def test_receipt_available_only_after_capture_and_only_to_owner(self):
        order = self.create_order()
        url = reverse("orders:receipt", args=[order.public_id])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.begin(order)
        self.capture(order)
        self.callback(order)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(b"".join(response.streaming_content).startswith(b"%PDF"))
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_other_customer_cannot_start(self):
        order = self.create_order()
        self.client.force_login(self.other)
        self.assertEqual(self.begin(order).status_code, 404)
        self.gateway.order.create.assert_not_called()

    def test_gateway_failure_does_not_recreate_or_release_stock(self):
        order = self.create_order()
        self.gateway.order.create.side_effect = TimeoutError
        self.assertEqual(self.begin(order).status_code, 409)
        self.assertEqual(self.begin(order).status_code, 409)
        self.gateway.order.create.assert_called_once()
        attempt = PaymentAttempt.objects.get(order=order)
        self.assertEqual(attempt.state, PaymentAttempt.State.UNCERTAIN)
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 2)

    @override_settings(RAZORPAY_KEY_ID="rzp_live_example")
    def test_live_key_rejected(self):
        order = self.create_order()
        self.assertEqual(self.begin(order).status_code, 409)
        self.assertFalse(PaymentAttempt.objects.exists())

    def test_signed_webhook_confirms_once(self):
        import json
        order = self.create_order()
        self.begin(order)
        payment = self.capture(order)
        data = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": payment}}})
        signature = hmac.new(b"test-webhook", data.encode(), hashlib.sha256).hexdigest()
        url = reverse("orders:payment_webhook")
        self.assertEqual(self.client.post(url, data, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE="invalid").status_code, 403)
        for _ in range(2):
            self.assertEqual(self.client.post(url, data, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=signature).status_code, 200)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(InventoryMovement.objects.filter(order=order, action="consume").count(), 1)


    def test_failed_transaction_recorded_and_retry_reuses_order(self):
        order = self.create_order()
        self.begin(order)
        failed = self.capture(order, id="pay_failed", status="failed", captured=False,
                              error_code="BAD_REQUEST_ERROR", error_reason="payment_failed", created_at=10)
        self.gateway.order.payments.return_value = {"items": [failed]}
        response = self.client.post(reverse("orders:payment_check", args=[order.public_id]),
                                    HTTP_ACCEPT="application/json")
        self.assertEqual(response.json()["state"], PaymentAttempt.State.FAILED)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.AWAITING_PAYMENT)
        self.assertContains(self.client.get(reverse("orders:list")), "Payment failed")
        self.assertEqual(GatewayPayment.objects.get(gateway_payment_id="pay_failed").status, "failed")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_on_hand, 10)
        self.assertEqual(self.product.reserved_quantity, 2)
        self.assertEqual(self.begin(order).status_code, 200)
        self.gateway.order.create.assert_called_once()
        self.capture(order, created_at=20)
        self.callback(order)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.PAID)
        self.assertEqual(GatewayPayment.objects.filter(attempt__order=order).count(), 2)

    def test_authorized_payment_blocks_retry(self):
        order = self.create_order()
        self.begin(order)
        self.gateway.order.payments.return_value = {"items": [
            self.capture(order, status="authorized", captured=False)]}
        response = self.begin(order)
        self.assertEqual(response.status_code, 409)
        self.assertIn("awaiting capture", response.json()["error"])
        self.gateway.order.create.assert_called_once()

    def test_created_payment_is_not_failure(self):
        order = self.create_order()
        self.begin(order)
        self.gateway.order.payments.return_value = {"items": [
            self.capture(order, status="created", captured=False)]}
        response = self.client.post(reverse("orders:payment_check", args=[order.public_id]), HTTP_ACCEPT="application/json")
        self.assertEqual(response.json()["state"], PaymentAttempt.State.READY)
        self.assertEqual(GatewayPayment.objects.get(attempt__order=order).status, "created")

    def test_coop_is_scoped_to_pending_order(self):
        order = self.create_order()
        url = reverse("orders:detail", args=[order.public_id])
        self.assertEqual(self.client.get(url)["Cross-Origin-Opener-Policy"], "same-origin-allow-popups")
        self.begin(order)
        self.capture(order)
        self.callback(order)
        self.assertEqual(self.client.get(url)["Cross-Origin-Opener-Policy"], "same-origin")

    def test_signed_failure_webhook_records_failure(self):
        import json
        order = self.create_order()
        self.begin(order)
        payment = self.capture(order, status="failed", captured=False,
                               error_reason="payment_failed")
        body = json.dumps({"event": "payment.failed", "payload": {"payment": {"entity": payment}}})
        signature = hmac.new(b"test-webhook", body.encode(), hashlib.sha256).hexdigest()
        response = self.client.post(reverse("orders:payment_webhook"), body,
                    content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=signature)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(PaymentAttempt.objects.get(order=order).state, PaymentAttempt.State.FAILED)
        self.assertEqual(GatewayPayment.objects.get(attempt__order=order).status, "failed")

    def test_admin_amount_formatted_in_rupees(self):
        from django.contrib.admin import AdminSite
        from .payment_admin import PaymentAttemptAdmin
        order = self.create_order()
        self.begin(order)
        attempt = PaymentAttempt.objects.get(order=order)
        attempt.amount_paise = 122000
        self.assertEqual(PaymentAttemptAdmin(PaymentAttempt, AdminSite()).amount_rupees(attempt), "₹1,220.00")
