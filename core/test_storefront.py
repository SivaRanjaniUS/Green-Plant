from django.test import TestCase
from django.urls import reverse

from .models import SiteSettings, ContentPage


class StorefrontContentTests(TestCase):

    def test_home_uses_database_brand(self):
        SiteSettings.objects.create(site_name="Test Green Plant")
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Test Green Plant")

    def test_published_information_page(self):
        ContentPage.objects.create(
            slug="shipping-policy", title="Shipping Policy",
            body="Demo shipping information", is_published=True,
        )
        response = self.client.get(reverse("core:content_page", args=["shipping-policy"]))
        self.assertContains(response, "Demo shipping information")

    def test_draft_information_page_not_visible(self):
        ContentPage.objects.create(
            slug="privacy-policy", title="Privacy Policy",
            body="Private draft text", is_published=False,
        )
        response = self.client.get(reverse("core:content_page", args=["privacy-policy"]))
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, "Private draft text", status_code=404)
