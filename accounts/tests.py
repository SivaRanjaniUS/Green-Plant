from urllib.parse import urlparse

from django.core import mail
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import User
from .tokens import email_verification_token


class AuthenticationTests(TestCase):

    password = "Mango-River#48-Blue"

    @classmethod
    def setUpTestData(cls):

        cls.verified_user = User.objects.create_user(
            email="verified@example.com",
            password=cls.password,
            email_verified_at=timezone.now()
        )

        cls.unverified_user = User.objects.create_user(
            email="unverified@example.com",
            password=cls.password
        )

        cls.inactive_user = User.objects.create_user(
            email="inactive@example.com",
            password=cls.password,
            email_verified_at=timezone.now(),
            is_active=False
        )

    # Test 1
    def test_registration(self):

        response = self.client.post(
            reverse("accounts:create_account"),
            {
                "email": "newcustomer@example.com",
                "password1": self.password,
                "password2": self.password
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in")
        )

        user = User.objects.get(
            email="newcustomer@example.com"
        )

        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertFalse(user.is_email_verified)
        self.assertEqual(len(mail.outbox), 1)

    # Test 2
    def test_duplicate_registration(self):

        response = self.client.post(
            reverse("accounts:create_account"),
            {
                "email": "VERIFIED@example.com",
                "password1": self.password,
                "password2": self.password
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in")
        )

        self.assertEqual(
            User.objects.filter(
                email__iexact="verified@example.com"
            ).count(),
            1
        )

        self.assertEqual(len(mail.outbox), 0)

    # Test 3
    def test_password_mismatch(self):

        response = self.client.post(
            reverse("accounts:create_account"),
            {
                "email": "invalid@example.com",
                "password1": self.password,
                "password2": "DifferentPassword#123"
            }
        )

        self.assertEqual(response.status_code, 200)

        self.assertFalse(
            User.objects.filter(
                email="invalid@example.com"
            ).exists()
        )

    # Test 4
    def test_unverified_login_blocked(self):

        response = self.client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.unverified_user.email,
                "password": self.password
            }
        )

        self.assertContains(response, "Please verify your email")
        self.assertNotIn("_auth_user_id", self.client.session)

    # Test 5
    def test_email_verification(self):

        user = self.unverified_user

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = email_verification_token.make_token(user)

        url = reverse(
            "accounts:verify_email",
            kwargs={
                "uidb64": uid,
                "token": token
            }
        )

        self.client.get(url)

        user.refresh_from_db()
        self.assertFalse(user.is_email_verified)

        response = self.client.post(
            url,
            {"password": self.password}
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in")
        )

        user.refresh_from_db()

        self.assertTrue(user.is_email_verified)

        self.assertFalse(
            email_verification_token.check_token(user, token)
        )

    # Test 6
    def test_verified_login(self):

        response = self.client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.verified_user.email,
                "password": self.password
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in_success")
        )

        self.assertIn("_auth_user_id", self.client.session)

    # Test 7
    def test_invalid_password(self):

        response = self.client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.verified_user.email,
                "password": "WrongPassword"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    # Test 8
    def test_inactive_user_login(self):

        response = self.client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.inactive_user.email,
                "password": self.password
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    # Test 9
    def test_logout(self):

        self.client.force_login(self.verified_user)

        url = reverse("accounts:sign_out")

        self.assertEqual(
            self.client.get(url).status_code,
            405
        )

        response = self.client.post(url)

        self.assertRedirects(
            response,
            reverse("accounts:sign_in")
        )

        self.assertNotIn("_auth_user_id", self.client.session)

    # Test 10
    def test_guest_access_blocked(self):

        response = self.client.get(
            reverse("accounts:sign_in_success")
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            response.url.startswith(
                reverse("accounts:sign_in")
            )
        )

    # Test 11
    def test_unsafe_redirect_blocked(self):

        response = self.client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.verified_user.email,
                "password": self.password,
                "next": "https://example.org"
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in_success")
        )

    # Test 12
    def test_resend_verification(self):

        response = self.client.post(
            reverse("accounts:resend_verification"),
            {"email": self.unverified_user.email}
        )

        self.assertRedirects(
            response,
            reverse("accounts:sign_in")
        )

        self.assertEqual(len(mail.outbox), 1)

    # Test 13
    def test_password_reset(self):

        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": self.verified_user.email}
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_done")
        )

        self.assertEqual(len(mail.outbox), 1)

        reset_link = next(
            line.strip()
            for line in mail.outbox[0].body.splitlines()
            if line.strip().startswith("http")
        )

        reset_path = urlparse(reset_link).path

        response = self.client.get(reset_path)

        self.assertEqual(response.status_code, 302)

        new_password = "Shore-Forest#72-Cedar"

        response = self.client.post(
            response.url,
            {
                "new_password1": new_password,
                "new_password2": new_password
            }
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_complete")
        )

        self.verified_user.refresh_from_db()

        self.assertTrue(
            self.verified_user.check_password(new_password)
        )

        self.assertFalse(
            self.verified_user.check_password(self.password)
        )

        response = self.client.get(reset_path)

        self.assertFalse(response.context["validlink"])

    # Test 14
    def test_unknown_email_reset(self):

        response = self.client.post(
            reverse("accounts:password_reset"),
            {"email": "unknown@example.com"}
        )

        self.assertRedirects(
            response,
            reverse("accounts:password_reset_done")
        )

        self.assertEqual(len(mail.outbox), 0)

    # Test 15
    def test_csrf_protection(self):

        client = Client(enforce_csrf_checks=True)

        response = client.post(
            reverse("accounts:sign_in"),
            {
                "username": self.verified_user.email,
                "password": self.password
            }
        )

        self.assertEqual(response.status_code, 403)