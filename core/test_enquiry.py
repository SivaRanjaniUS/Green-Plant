from django.test import Client, TestCase
from django.urls import reverse
from .models import Enquiry


class EnquiryTests(TestCase):
    def setUp(self):
        self.url = reverse("core:enquiry")
        self.valid = {
            "name": "Demo Customer", "phone": "9000000000",
            "email": "demo@example.test", "message": "Is wholesale available?",
        }

    def test_form_get(self):
        self.assertContains(self.client.get(self.url), "ENQUIRY")

    def test_valid_enquiry_saved_and_redirected(self):
        response = self.client.post(self.url, self.valid, follow=True)
        self.assertRedirects(response, self.url)
        self.assertContains(response, "Your enquiry has been recorded")
        self.assertEqual(Enquiry.objects.count(), 1)
        self.assertEqual(Enquiry.objects.get().email, self.valid["email"])

    def test_invalid_enquiry_not_saved(self):
        self.assertContains(
            self.client.post(self.url, {**self.valid, "phone": "abc", "email": "wrong"}),
            "Enter a valid 10-digit phone number.",
        )
        self.assertFalse(Enquiry.objects.exists())

    def test_honeypot_blocks_submission(self):
        self.client.post(self.url, {**self.valid, "website": "spam"})
        self.assertFalse(Enquiry.objects.exists())

    def test_csrf_required(self):
        response = Client(enforce_csrf_checks=True).post(self.url, self.valid)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Enquiry.objects.exists())

    def test_too_long_phone_rejected(self):
        response = self.client.post(self.url, {**self.valid, "phone": "987654321012"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Enquiry.objects.exists())

    def test_one_character_message_rejected(self):
        response = self.client.post(self.url, {**self.valid, "message": "j"})
        self.assertContains(response, "at least 10 characters")
        self.assertFalse(Enquiry.objects.exists())
