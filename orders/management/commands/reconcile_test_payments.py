"""Fetch provider-verified transactions for existing orders, without creating payments."""
from django.core.management.base import BaseCommand
from orders.payment_models import PaymentAttempt
from orders.payment_services import reconcile, PaymentError

class Command(BaseCommand):
    help = "Refresh recorded test payment transactions from Razorpay."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        attempts = PaymentAttempt.objects.filter(gateway_order_id__isnull=False).order_by("-created_at")[:max(1, min(100, options["limit"]))]
        for attempt in attempts:
            try:
                reconcile(attempt, refresh=True)
                attempt.refresh_from_db()
                self.stdout.write(f"{attempt.order.order_number}: {attempt.get_state_display()}")
            except PaymentError as exc:
                self.stdout.write(self.style.WARNING(f"{attempt.order.order_number}: {exc}"))
