from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from catalog.models import Category, ProductType, Product
from .services import GUEST_CART


class CartUXTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Hair Care", slug="hair-care")
        product_type = ProductType.objects.create(category=category, name="Hair Oil", slug="hair-oil")
        cls.product = Product.objects.create(product_type=product_type, name="UX Test Oil", slug="ux-test-oil",
                                            sku="UX-001", price=Decimal("125.00"), stock_on_hand=10)

    def setUp(self):
        self.client.post(reverse("shopping:cart_add", args=[self.product.pk]), {"quantity": 2})

    def update(self, quantity):
        return self.client.post(reverse("shopping:cart_update", args=[self.product.pk]), {"quantity": quantity},
                                HTTP_X_REQUESTED_WITH="XMLHttpRequest", HTTP_ACCEPT="application/json")

    def test_quantity_update_recalculates_backend_totals(self):
        response = self.update(5)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["quantity"], 5)
        self.assertEqual(response.json()["line_total"], "625.00")
        self.assertEqual(response.json()["subtotal"], "625.00")
        self.assertEqual(response.json()["cart_count"], 5)
        self.assertEqual(self.client.session[GUEST_CART][str(self.product.pk)], 5)

    def test_overstock_returns_previous_quantity_and_total(self):
        response = self.update(11)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertEqual(response.json()["quantity"], 2)
        self.assertEqual(response.json()["subtotal"], "250.00")

    def test_zero_update_removes_product(self):
        response = self.update(0)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["cart_count"], 0)
        self.assertEqual(response.json()["subtotal"], "0.00")
        self.assertEqual(self.client.session[GUEST_CART], {})

    def test_catalog_and_wishlist_show_quantity_controls(self):
        response = self.client.get(reverse("catalog:product_detail", args=[self.product.slug]))
        self.assertContains(response, "data-cart-quantity")
        self.client.post(reverse("shopping:wishlist_add", args=[self.product.pk]))
        self.assertContains(self.client.get(reverse("shopping:wishlist")), "data-cart-quantity")

    def test_non_ajax_quantity_update_preserves_public_page(self):
        destination = reverse("catalog:product_detail", args=[self.product.slug])
        response = self.client.post(reverse("shopping:cart_update", args=[self.product.pk]),
                                    {"quantity": 3, "next": destination})
        self.assertRedirects(response, destination)
