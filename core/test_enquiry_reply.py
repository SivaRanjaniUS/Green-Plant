from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import Enquiry


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EnquiryReplyTests(TestCase):
    def test_saved_reply_requires_admin_and_sends_once(self):
        enquiry = Enquiry.objects.create(name="Example", email="customer@example.test",
            phone="9000000000", message="Is wholesale available?", reply_message="Thank you for asking about wholesale.")
        url = reverse("admin:core_enquiry_changelist")
        data = {"action": "send_saved_reply", "_selected_action": [str(enquiry.pk)]}
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 0)
        user = get_user_model().objects.create_superuser(email="staff@example.test", password="Admin-test-password-123")
        self.client.force_login(user)
        self.client.post(url, data)
        enquiry.refresh_from_db()
        self.assertIsNotNone(enquiry.replied_at)
        self.assertTrue(enquiry.is_reviewed)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [enquiry.email])
        self.client.post(url, data)
        self.assertEqual(len(mail.outbox), 1)
