from django.core.management.base import BaseCommand, CommandError
from orders.payment_models import PaymentAttempt
from orders.payment_notifications import send_payment_confirmation


class Command(BaseCommand):
    help = "Send or retry the confirmation for ONE verified test payment."

    def add_arguments(self, parser):
        parser.add_argument("--order", required=True, help="Green Plant order number")
        parser.add_argument("--apply", action="store_true")

    def handle(self, *args, **options):
        attempt = PaymentAttempt.objects.filter(order__order_number=options["order"], state=PaymentAttempt.State.CAPTURED, order__paid_at__isnull=False).first()
        if not attempt:
            raise CommandError("No verified captured payment for this order.")
        if attempt.confirmation_email_sent_at:
            self.stdout.write("Confirmation already accepted by email provider; duplicate skipped.")
            return
        if not options["apply"]:
            self.stdout.write("Dry run: a confirmation would be sent to the order customer.")
            return
        if not send_payment_confirmation(attempt.pk):
            raise CommandError("Confirmation could not be sent; check the application log.")
        self.stdout.write(self.style.SUCCESS("Confirmation accepted by email provider. Check Brevo delivery logs."))
