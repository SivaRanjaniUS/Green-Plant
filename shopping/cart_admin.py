from django.contrib import admin
from .cart_models import Cart, CartItem, GuestMerge, WishlistItem


class ReadOnlyShoppingAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Cart)
class CartAdmin(ReadOnlyShoppingAdmin):
    list_display = ("user", "updated_at")
    search_fields = ("user__email",)


@admin.register(CartItem)
class CartItemAdmin(ReadOnlyShoppingAdmin):
    list_display = ("cart", "product", "quantity")
    search_fields = ("cart__user__email", "product__name", "product__sku")


@admin.register(WishlistItem)
class WishlistItemAdmin(ReadOnlyShoppingAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__email", "product__name")


@admin.register(GuestMerge)
class GuestMergeAdmin(ReadOnlyShoppingAdmin):
    list_display = ("user", "token", "created_at")
    search_fields = ("user__email",)
