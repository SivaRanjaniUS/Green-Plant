from django.contrib import admin, messages
from . import checkout_services as services
from .order_models import (InventoryMovement, Order, OrderItem, OrderStatusHistory,
                           ShippingSettings, StockReservation)


@admin.register(ShippingSettings)
class ShippingSettingsAdmin(admin.ModelAdmin):
    list_display = ("standard_label", "standard_charge", "free_shipping_above", "reservation_minutes")

    def has_add_permission(self, request):
        return super().has_add_permission(request) and not ShippingSettings.objects.exists()

    def save_model(self, request, obj, form, change):
        obj.pk = 1
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class OrderItemsInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ("product", "product_name", "sku", "size_label", "unit_price", "quantity", "line_total")
    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(ReadOnlyAdmin):
    list_display = ("order_number", "customer_email", "status", "total", "created_at")
    list_filter = ("status", "source", "created_at")
    search_fields = ("order_number", "customer_email")
    inlines = (OrderItemsInline,)
    actions = ("mark_processing", "mark_shipped", "mark_delivered")

    def _advance(self, request, queryset, target):
        count = sum(services.advance_fulfilment(pk, target) for pk in queryset.values_list("pk", flat=True))
        self.message_user(request, f"{count} order(s) advanced. Invalid transitions were skipped.", messages.SUCCESS)

    @admin.action(description="Move paid orders to Processing")
    def mark_processing(self, request, queryset):
        self._advance(request, queryset, Order.Status.PROCESSING)

    @admin.action(description="Move processing orders to Shipped")
    def mark_shipped(self, request, queryset):
        self._advance(request, queryset, Order.Status.SHIPPED)

    @admin.action(description="Move shipped orders to Delivered")
    def mark_delivered(self, request, queryset):
        self._advance(request, queryset, Order.Status.DELIVERED)


@admin.register(StockReservation)
class StockReservationAdmin(ReadOnlyAdmin):
    list_display = ("item", "quantity", "state", "created_at", "resolved_at")
    list_filter = ("state",)


@admin.register(InventoryMovement)
class InventoryMovementAdmin(ReadOnlyAdmin):
    list_display = ("product", "order", "action", "quantity", "stock_after", "reserved_after", "created_at")
    list_filter = ("action",)


@admin.register(OrderStatusHistory)
class OrderStatusHistoryAdmin(ReadOnlyAdmin):
    list_display = ("order", "status", "changed_at")
    list_filter = ("status",)
