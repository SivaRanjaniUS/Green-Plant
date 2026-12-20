from django.contrib import admin
from .models import (
    SiteSettings,
    Banner,
    Testimonial,
    BusinessHighlight,
    ContentPage,
)

@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):

    list_display = ("site_name", "updated_at")

    readonly_fields = ("updated_at",)

    fieldsets = (
        ("Brand Information", {
            "fields": (
                "site_name",
                "tagline",
                "header_logo",
                "footer_logo",
                "favicon"
            )
        }),

        ("Contact Information", {
            "fields": (
                "contact_email",
                "phone",
                "address"
            )
        }),

        ("Social Media", {
            "fields": ("social_urls",)
        }),

        ("Receipt Settings", {
            "fields": ("receipt_note",)
        }),

        ("Last Updated", {
            "fields": ("updated_at",)
        }),
    )

    def has_add_permission(self, request):

        return (
            super().has_add_permission(request)
            and not SiteSettings.objects.exists()
        )

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "display_order",
        "is_active",
    )

    list_filter = ("is_active",)

    list_editable = ("display_order", "is_active")

    search_fields = ("title",)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):

    list_display = (
        "customer_name",
        "location",
        "is_approved",
        "display_order",
    )

    list_filter = ("is_approved",)

    list_editable = ("is_approved", "display_order")

    search_fields = ("customer_name", "location")


@admin.register(BusinessHighlight)
class BusinessHighlightAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "display_order",
        "is_active",
    )

    list_filter = ("is_active",)

    list_editable = ("display_order", "is_active")

    search_fields = ("title",)


@admin.register(ContentPage)
class ContentPageAdmin(admin.ModelAdmin):

    list_display = (
        "title",
        "slug",
        "is_published",
        "updated_at",
    )

    list_filter = ("is_published",)

    prepopulated_fields = {"slug": ("title",)}

    search_fields = ("title", "body")

from .models import Certification


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "is_demo",
        "is_active",
        "display_order",
    )

    list_filter = (
        "is_demo",
        "is_active",
    )

    search_fields = (
        "name",
        "evidence_reference",
    )

    ordering = (
        "display_order",
        "name",
    )

# Register the staff-only enquiry review panel.
from . import enquiry_admin  # noqa: F401
