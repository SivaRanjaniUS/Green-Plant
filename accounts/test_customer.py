from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .customer_models import Address


class CustomerAccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.customer = User.objects.create_user(email="customer@example.com", password="Safe-test-pass-42",
                                               email_verified_at=timezone.now())
        cls.other = User.objects.create_user(email="other@example.com", password="Safe-test-pass-42",
                                            email_verified_at=timezone.now())

    def setUp(self):
        self.client.force_login(self.customer)

    def data(self, **extra):
        return {
            "full_name": "Demo Recipient", "phone": "9876543210",
            "address_line1": "10 Sample Street", "city": "Chennai",
            "state": "Tamil Nadu", "postal_code": "600001", **extra
        }

    def create_address(self, user, **extra):
        return Address.objects.create(user=user, **self.data(**extra))

    def test_guest_cannot_access_profile_or_addresses(self):
        self.client.logout()
        for name in ["profile", "addresses", "address_add"]:
            response = self.client.get(reverse(f"accounts:{name}"))
            self.assertRedirects(response, reverse("accounts:sign_in") + "?next=" + reverse(f"accounts:{name}"),
                                 fetch_redirect_response=False)

    def test_update_own_profile_cannot_change_email_or_role(self):
        response = self.client.post(reverse("accounts:profile_edit"), {
            "first_name": "Demo", "last_name": "Customer", "phone": "9876543210",
            "is_staff": "on", "email": "attacker@example.com",
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.first_name, "Demo")
        self.assertEqual(self.customer.email, "customer@example.com")
        self.assertFalse(self.customer.is_staff)

    def test_first_address_is_default(self):
        response = self.client.post(reverse("accounts:address_add"), self.data())
        self.assertRedirects(response, reverse("accounts:addresses"))
        self.assertTrue(Address.objects.get(user=self.customer).is_default)

    def test_invalid_pin_is_rejected(self):
        response = self.client.post(reverse("accounts:address_add"), self.data(postal_code="123"))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Address.objects.filter(user=self.customer).exists())

    def test_second_address_can_be_made_default(self):
        first = self.create_address(self.customer, is_default=True)
        response = self.client.post(reverse("accounts:address_add"), self.data(make_default="on"))
        self.assertRedirects(response, reverse("accounts:addresses"))
        first.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertEqual(Address.objects.filter(user=self.customer, is_default=True).count(), 1)

    def test_address_ownership_enforced(self):
        foreign = self.create_address(self.other, full_name="Other Person", is_default=True)
        self.assertNotContains(self.client.get(reverse("accounts:addresses")), "Other Person")
        for name in ["address_edit", "address_delete"]:
            url = reverse(f"accounts:{name}", args=[foreign.pk])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url, self.data()).status_code, 404)
        url = reverse("accounts:address_default", args=[foreign.pk])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Address.objects.filter(pk=foreign.pk).exists())

    def test_edit_own_address(self):
        address = self.create_address(self.customer, is_default=True)
        response = self.client.post(reverse("accounts:address_edit", args=[address.pk]),
                                    self.data(city="Erode"))
        self.assertRedirects(response, reverse("accounts:addresses"))
        address.refresh_from_db()
        self.assertEqual(address.city, "Erode")
        self.assertTrue(address.is_default)

    def test_delete_requires_post_and_promotes_remaining_address(self):
        first = self.create_address(self.customer, is_default=True)
        second = self.create_address(self.customer)
        url = reverse("accounts:address_delete", args=[first.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertTrue(Address.objects.filter(pk=first.pk).exists())
        self.assertRedirects(self.client.post(url), reverse("accounts:addresses"))
        second.refresh_from_db()
        self.assertTrue(second.is_default)

    def test_set_default_is_post_only(self):
        first = self.create_address(self.customer, is_default=True)
        second = self.create_address(self.customer)
        url = reverse("accounts:address_default", args=[second.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), reverse("accounts:addresses"))
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)
