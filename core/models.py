from django.db import models

from .validators import (
    validate_image_upload,
    validate_social_urls,
    validate_internal_link,
)


class SiteSettings(models.Model):

    id = models.PositiveSmallIntegerField(
        primary_key=True,
        default=1,
        editable=False
    )

    site_name = models.CharField(
        max_length=100,
        default="Green Plant"
    )

    tagline = models.CharField(
        max_length=200,
        default="Pure herbal products"
    )

    header_logo = models.ImageField(
        upload_to="branding/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    footer_logo = models.ImageField(
        upload_to="branding/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    favicon = models.ImageField(
        upload_to="branding/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    contact_email = models.EmailField(blank=True)

    phone = models.CharField(max_length=30, blank=True)

    website_display = models.CharField(max_length=200, blank=True)

    address = models.TextField(blank=True)

    social_urls = models.JSONField(
        default=dict,
        blank=True,
        validators=[validate_social_urls]
    )

    receipt_note = models.TextField(blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:

        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="core_single_site_settings"
            )
        ]

    def __str__(self):
        return self.site_name


class Banner(models.Model):

    title = models.CharField(max_length=200)

    subtitle = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="banners/",
        max_length=255,
        validators=[validate_image_upload]
    )

    link_url = models.CharField(
        max_length=300,
        blank=True,
        validators=[validate_internal_link]
    )

    display_order = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.title


class Testimonial(models.Model):

    customer_name = models.CharField(max_length=100)

    location = models.CharField(max_length=100, blank=True)

    quote = models.TextField()

    image = models.ImageField(
        upload_to="testimonials/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    is_approved = models.BooleanField(default=False)

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.customer_name


class BusinessHighlight(models.Model):

    title = models.CharField(max_length=150)

    description = models.TextField(blank=True)

    icon = models.ImageField(
        upload_to="highlights/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    display_order = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self):
        return self.title


class ContentPage(models.Model):

    title = models.CharField(max_length=200)

    slug = models.SlugField(unique=True)

    body = models.TextField()

    image = models.ImageField(
        upload_to="pages/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    is_published = models.BooleanField(default=False)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

class Certification(models.Model):

    name = models.CharField(max_length=150, unique=True)

    logo = models.ImageField(
        upload_to="certifications/",
        max_length=255,
        validators=[validate_image_upload]
    )

    evidence_reference = models.CharField(
        max_length=255,
        blank=True
    )

    is_demo = models.BooleanField(default=True)

    is_active = models.BooleanField(default=False)

    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.is_active and not self.is_demo:

            if not self.evidence_reference.strip():
                raise ValidationError({
                    "evidence_reference":
                    "Provide supporting evidence before publishing."
                })

    def __str__(self):
        return self.name

class Enquiry(models.Model):
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=25)
    email = models.EmailField()
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    is_reviewed = models.BooleanField(default=False)
    reply_message = models.TextField(max_length=2000, blank=True, help_text="Save the response, then use Send saved reply in the enquiry list.")
    replied_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Enquiries"

    def __str__(self):
        return f"{self.name} — {self.created_at:%Y-%m-%d}"
