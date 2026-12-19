from django.core.management.base import BaseCommand
from orders.checkout_services import release_expired_orders

class Command(BaseCommand):
    help = "Release expired reservations for orders where no payment has been initiated."
    def handle(self, *args, **options):
        count = release_expired_orders()
        self.stdout.write(self.style.SUCCESS(f"Released {count} expired order reservations."))
