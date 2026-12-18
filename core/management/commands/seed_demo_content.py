from django.core.management.base import BaseCommand

from core.models import Certification, Testimonial
from catalog.models import Product
from catalog.management.commands.seed_catalog import AssetSource


CERTIFICATIONS = [
    ("Ministry of AYUSH", "logo 1.png"),
    ("MSME", "logo 2.png"),
    ("FSSAI", "logo 3.png"),
]


TESTIMONIALS = [
    ("Jothi", "Customer review image 1.png"),
    ("Amutha", "Customer review image 2.png"),
]


TOP_RATED_SKUS = [
    "GP-HT-001",
    "GP-HC-001",
    "GP-HC-003",
]


class Command(BaseCommand):

    help = "Populate clearly labelled prototype demonstration content."

    def add_arguments(self, parser):

        parser.add_argument(
            "--assets",
            required=True
        )

    def handle(self, *args, **options):

        with AssetSource(options["assets"]) as assets:

            for name, filename in CERTIFICATIONS + TESTIMONIALS:
                assets.get(filename)

            for order, (name, filename) in enumerate(
                CERTIFICATIONS, 1
            ):

                if Certification.objects.filter(name=name).exists():
                    continue

                certification = Certification(
                    name=name,
                    is_active=True,
                    is_demo=True,
                    display_order=order,
                )

                certification.logo.save(
                    filename,
                    assets.get(filename),
                    save=False
                )

                certification.save()

            for order, (name, filename) in enumerate(
                TESTIMONIALS, 1
            ):

                if Testimonial.objects.filter(
                    customer_name=name
                ).exists():
                    continue

                testimonial = Testimonial(
                    customer_name=name,
                    location="India",
                    quote=(
                        "DEMO: Sample testimonial from the supplied "
                        "Figma prototype, not verified customer feedback. "
                        "Your products are very good quality and useful "
                        "to us. Thank you so much for the products. "
                        "I used your hair oil and skin care products. "
                        "It is awesome."
                    ),
                    is_approved=True,
                    display_order=order,
                )

                testimonial.image.save(
                    filename,
                    assets.get(filename),
                    save=False
                )

                testimonial.save()

        Product.objects.filter(
            sku__in=TOP_RATED_SKUS,
            is_top_rated=False,
            rating_evidence=""
        ).update(
            is_top_rated=True,
            rating_evidence=(
                "DEMO: Figma prototype selection. "
                "Not an independently verified customer rating."
            )
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Prototype demonstration content is ready."
            )
        )