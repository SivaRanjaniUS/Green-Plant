from django.contrib import admin

from .models import (
    Category,
    ProductType,
    Product,
    ProductImage,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "display_order",
        "is_active",
    )

    list_editable = ("display_order", "is_active")

    search_fields = ("name",)

    prepopulated_fields = {"slug": ("name",)}


@admin.register(ProductType)
class ProductTypeAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "category",
        "display_order",
        "is_active",
    )

    list_filter = ("category", "is_active")

    list_editable = ("display_order", "is_active")

    search_fields = ("name",)

    prepopulated_fields = {"slug": ("name",)}


class ProductImageInline(admin.TabularInline):

    model = ProductImage

    extra = 1

    ordering = ("-is_primary", "display_order", "id")

    fields = (
        "image",
        "alt_text",
        "is_primary",
        "display_order",
    )


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "sku",
        "product_type",
        "price",
        "sale_price",
        "available_stock",
        "is_active",
    )

    list_filter = (
        "product_type__category",
        "product_type",
        "is_active",
        "is_best_seller",
        "is_top_rated",
    )

    search_fields = (
        "name",
        "sku",
        "description",
    )

    prepopulated_fields = {"slug": ("name",)}

    readonly_fields = (
        "reserved_quantity",
        "available_stock",
        "created_at",
        "updated_at",
    )

    inlines = [ProductImageInline]

    fieldsets = (

        ("Product Information", {
            "fields": (
                "product_type",
                "name",
                "slug",
                "sku",
                "description",
                "size_label",
            )
        }),

        ("Pricing", {
            "fields": ("price", "sale_price")
        }),

        ("Inventory", {
            "fields": (
                "stock_on_hand",
                "reserved_quantity",
                "available_stock",
                "low_stock_threshold",
            )
        }),

        ("Storefront Display", {
            "fields": (
                "is_active",
                "is_best_seller",
                "is_top_rated",
                "rating_evidence",
                "display_order",
            )
        }),

        ("Important Dates", {
            "fields": ("created_at", "updated_at")
        }),

    )

    def has_delete_permission(self, request, obj=None):
        return False