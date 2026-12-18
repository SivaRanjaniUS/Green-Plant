from django.contrib import admin
from .customer_models import Address


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    # Staff with view permission can inspect saved addresses, but customers
    # control their own changes. Fulfilment will use the order's address snapshot.
    list_display = ("full_name", "user", "city", "state", "postal_code", "is_default")
    list_filter = ("state", "is_default")
    search_fields = ("user__email", "full_name", "postal_code")
    list_select_related = ("user",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
