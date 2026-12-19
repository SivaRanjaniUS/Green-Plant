from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from catalog.models import Category, ProductType, Product
from .cart_models import Cart, CartItem, WishlistItem, GuestMerge
from . import services


class ShoppingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        category = Category.objects.create(name="Hair Care", slug="hair-care")
        product_type = ProductType.objects.create(category=category, name="Hair Oil", slug="hair-oil")
        cls.product = Product.objects.create(product_type=product_type, name="Sample Hair Oil", slug="sample-hair-oil",
            sku="SHOP-001", price=Decimal("100.00"), stock_on_hand=12, reserved_quantity=2)
        cls.other_product = Product.objects.create(product_type=product_type, name="Second Hair Oil", slug="second-hair-oil",
            sku="SHOP-002", price=Decimal("150.00"), stock_on_hand=5)
        User = get_user_model()
        cls.user = User.objects.create_user(email="buyer@example.com", password="Good-test-password42", email_verified_at=timezone.now())
        cls.other_user = User.objects.create_user(email="other@example.com", password="Good-test-password42", email_verified_at=timezone.now())

    def post_product(self, name, product=None, **data):
        return self.client.post(reverse(f"shopping:{name}", args=[(product or self.product).pk]), data)

    def login(self, next_url=None):
        return self.client.post(reverse("accounts:sign_in"), {
            "username": self.user.email, "password": "Good-test-password42", "next": next_url or reverse("core:home"),
        })

    def test_guest_cart_uses_server_price_and_does_not_reserve_inventory(self):
        self.post_product("cart_add", quantity=2, price="1")
        response = self.client.get(reverse("shopping:cart"))
        self.assertContains(response, "200.00")
        self.assertEqual(response.context["subtotal"], Decimal("200.00"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.reserved_quantity, 2)
        self.assertFalse(Cart.objects.exists())

    def test_guest_update_and_remove(self):
        self.post_product("cart_add", quantity=2)
        self.post_product("cart_update", quantity=4)
        self.assertEqual(self.client.session[services.GUEST_CART][str(self.product.pk)], 4)
        self.post_product("cart_remove")
        self.assertEqual(self.client.session[services.GUEST_CART], {})

    def test_invalid_quantity_rejected(self):
        for quantity in ["0", "-1", "abc", "11"]:
            self.post_product("cart_add", quantity=quantity)
        self.assertFalse(self.client.session.get(services.GUEST_CART))

    def test_inactive_product_rejected(self):
        Product.objects.filter(pk=self.product.pk).update(is_active=False)
        self.post_product("cart_add", quantity=1)
        self.post_product("wishlist_add")
        self.assertFalse(self.client.session.get(services.GUEST_CART))
        self.assertFalse(self.client.session.get(services.GUEST_WISHLIST))

    def test_wishlist_add_remove_idempotent(self):
        self.post_product("wishlist_add")
        self.post_product("wishlist_add")
        self.assertEqual(self.client.session[services.GUEST_WISHLIST], [self.product.pk])
        self.assertContains(self.client.get(reverse("shopping:wishlist")), self.product.name)
        self.post_product("wishlist_remove")
        self.post_product("wishlist_remove")
        self.assertEqual(self.client.session[services.GUEST_WISHLIST], [])

    def test_mutation_requires_post(self):
        for name in ["cart_add", "cart_remove", "cart_update", "wishlist_add", "wishlist_remove", "buy_now"]:
            self.assertEqual(self.client.get(reverse(f"shopping:{name}", args=[self.product.pk])).status_code, 405)

    def test_account_cart_and_wishlist_are_isolated(self):
        self.client.force_login(self.user)
        self.post_product("cart_add", quantity=2)
        self.post_product("wishlist_add")
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 2)
        self.assertTrue(WishlistItem.objects.filter(user=self.user, product=self.product).exists())
        self.client.logout()
        self.client.force_login(self.other_user)
        self.assertEqual(self.client.get(reverse("shopping:cart")).context["rows"], [])
        self.assertEqual(self.client.get(reverse("shopping:wishlist")).context["rows"], [])
        self.post_product("cart_remove")
        self.post_product("wishlist_remove")
        self.assertTrue(CartItem.objects.filter(cart__user=self.user).exists())
        self.assertTrue(WishlistItem.objects.filter(user=self.user).exists())

    def test_merge_guest_into_existing_cart_and_wishlist(self):
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=2)
        WishlistItem.objects.create(user=self.user, product=self.product)
        self.post_product("cart_add", quantity=3)
        self.post_product("wishlist_add")
        self.post_product("wishlist_add", self.other_product)
        response = self.login(reverse("shopping:cart"))
        self.assertRedirects(response, reverse("shopping:cart"))
        self.assertEqual(CartItem.objects.get(cart=cart, product=self.product).quantity, 5)
        self.assertEqual(WishlistItem.objects.filter(user=self.user).count(), 2)
        self.assertNotIn(services.GUEST_CART, self.client.session)
        self.assertNotIn(services.GUEST_WISHLIST, self.client.session)
        self.assertEqual(GuestMerge.objects.filter(user=self.user).count(), 1)

    def test_merge_token_cannot_double_add(self):
        self.post_product("cart_add", quantity=2)
        token = self.client.session[services.MERGE_TOKEN]
        self.login()
        self.client.logout()
        session = self.client.session
        session[services.GUEST_CART] = {str(self.product.pk): 2}
        session[services.MERGE_TOKEN] = token
        session.save()
        self.login()
        self.assertEqual(CartItem.objects.get(cart__user=self.user).quantity, 2)
        self.assertEqual(GuestMerge.objects.count(), 1)

    def test_merge_caps_quantity_to_available_stock(self):
        cart = Cart.objects.create(user=self.user)
        CartItem.objects.create(cart=cart, product=self.product, quantity=8)
        self.post_product("cart_add", quantity=5)
        self.login()
        self.assertEqual(CartItem.objects.get(cart=cart).quantity, 10)

    def test_checkout_requires_login(self):
        self.post_product("cart_add", quantity=1)
        url = reverse("shopping:checkout")
        response = self.client.get(url)
        self.assertRedirects(response, reverse("accounts:sign_in") + "?next=" + url, fetch_redirect_response=False)

    def test_buy_now_keeps_other_cart_items(self):
        self.post_product("cart_add", self.other_product, quantity=1)
        response = self.post_product("buy_now", quantity=1)
        destination = reverse("shopping:checkout") + "?mode=buy-now"
        self.assertRedirects(response, destination, fetch_redirect_response=False)
        self.assertRedirects(self.login(destination), destination)
        review = self.client.get(destination)
        self.assertEqual([row["product"].pk for row in review.context["rows"]], [self.product.pk])
        self.assertTrue(CartItem.objects.filter(cart__user=self.user, product=self.other_product).exists())
        self.assertFalse(CartItem.objects.filter(cart__user=self.user, product=self.product).exists())

    def test_stock_change_blocks_checkout(self):
        self.client.force_login(self.user)
        self.post_product("cart_add", quantity=3)
        Product.objects.filter(pk=self.product.pk).update(stock_on_hand=2)
        response = self.client.get(reverse("shopping:cart"))
        self.assertFalse(response.context["can_checkout"])
        self.assertRedirects(self.client.get(reverse("shopping:checkout")), reverse("shopping:cart"))

    def test_external_redirect_blocked(self):
        response = self.post_product("cart_add", quantity=1, next="https://evil.example/")
        self.assertRedirects(response, reverse("shopping:cart"))

    def test_session_isolation(self):
        self.post_product("cart_add", quantity=1)
        self.post_product("wishlist_add")
        second = Client()
        self.assertEqual(second.get(reverse("shopping:cart")).context["rows"], [])
        self.assertEqual(second.get(reverse("shopping:wishlist")).context["rows"], [])

    def test_profile_display_and_edit_are_separate(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("accounts:profile"))
        self.assertContains(response, "Edit Profile")
        self.assertEqual(self.client.get(reverse("accounts:profile_edit")).status_code, 200)
        self.assertEqual(self.client.post(reverse("accounts:profile")).status_code, 405)
