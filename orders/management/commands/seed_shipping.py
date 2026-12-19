from django.core.management.base import BaseCommand
from orders.order_models import ShippingSettings

class Command(BaseCommand):
    help = "Create editable shipping settings without overwriting existing settings."
    def handle(self, *args, **options):
        settings, created = ShippingSettings.objects.get_or_create(pk=1)
        self.stdout.write(self.style.SUCCESS(
            f"{'Created' if created else 'Preserved'} shipping settings: "
            f"₹{settings.standard_charge} standard; free above ₹{settings.free_shipping_above}."))
