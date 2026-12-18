from decimal import Decimal
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Category, ProductType, Product, ProductImage


class StorefrontCatalogueTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Hair Care", slug="hair-care")
        cls.product_type = ProductType.objects.create(category=cls.category, name="Hair Oil", slug="hair-oil")
        cls.product = Product.objects.create(
            product_type=cls.product_type, name="Demo Hair Oil",
            slug="demo-hair-oil", sku="TEST-001", size_label="100 ml",
            price=Decimal("100.00"), stock_on_hand=12,
            reserved_quantity=2, is_best_seller=True,
        )
        Product.objects.create(
            product_type=cls.product_type, name="Hidden Hair Oil",
            slug="hidden-hair-oil", sku="TEST-002", size_label="100 ml",
            price=Decimal("120.00"), stock_on_hand=1, is_active=False,
        )

    def test_category_display_excludes_inactive_products(self):
        response = self.client.get(reverse("catalog:category", args=["hair-care"]))
        self.assertContains(response, "Demo Hair Oil")
        self.assertNotContains(response, "Hidden Hair Oil")

    def test_search_matches_category_and_type(self):
        response = self.client.get(reverse("catalog:search"), {"q": "Hair care products"})
        self.assertContains(response, "Demo Hair Oil")

    def test_inactive_category_blocks_product(self):
        self.category.is_active = False
        self.category.save(update_fields=["is_active"])
        response = self.client.get(reverse("catalog:product_detail", args=["demo-hair-oil"]))
        self.assertEqual(response.status_code, 404)

    def test_available_stock(self):
        self.assertEqual(self.product.available_stock, 10)
        self.assertEqual(self.product.current_price, Decimal("100.00"))

    def test_invalid_sale_price_rejected_by_db(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.filter(pk=self.product.pk).update(sale_price=Decimal("101.00"))

    def test_primary_image_is_unique(self):
        ProductImage.objects.create(product=self.product, image="products/test.png", is_primary=True)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ProductImage.objects.create(product=self.product, image="products/second.png", is_primary=True)
