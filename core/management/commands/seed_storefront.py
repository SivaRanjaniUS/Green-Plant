"""Populate editable demonstration homepage and content page records."""

from django.core.management.base import BaseCommand
from core.models import Banner, BusinessHighlight, ContentPage
from catalog.management.commands.seed_catalog import AssetSource


BANNERS = [
    ("GREEN PLANT — Ayurvedic and herbal products", "Pure herbal products", "Green plant pure herbal products home page image.png"),
    ("Green Plant herbal products", "", "Green plant pure herbal products home page image 1.png"),
]

HIGHLIGHTS = [
    ("Curated Products", "Explore our herbal and Ayurvedic product range.", "leaf icon.png"),
    ("Product Range", "Browse products organised by category.", "Hand made icon.png"),
    ("Product Information", "Product details and ingredients are subject to business confirmation.", "100%natural icon.png"),
    ("Free Shipping", "Free shipping applies to demonstration orders above ₹499.", "shipping icon.png"),
]

PAGES = [
    ("About Us", "about-us", "Green Plant is a demonstration storefront for Ayurvedic and herbal products. Explore our product catalogue and contact the business for product information and wholesale enquiries. Business details require confirmation before commercial launch."),
    ("Shipping Policy", "shipping-policy", "Demonstration orders above ₹499 qualify for free shipping. Shipping charges, delivery estimates and supported regions will be configurable in checkout. Actual fees and courier coverage require business confirmation."),
    ("Privacy Policy", "privacy-policy", "This is a training demonstration. Use fictional customer and address details. Account data is stored to support authentication and the shopping experience. The final business privacy policy must be reviewed before commercial launch."),
    ("Return & Refund", "return-refund", "This is a test-payment demonstration; no real purchases are processed. Commercial return and refund eligibility, time limits and procedures require business confirmation."),
]


class Command(BaseCommand):
    help = "Create editable demo homepage content and information pages."

    def add_arguments(self, parser):
        parser.add_argument("--assets", required=True)

    def handle(self, *args, **options):
        with AssetSource(options["assets"]) as assets:
            for _, _, image in [*BANNERS, *HIGHLIGHTS]:
                assets.get(image)

            if Banner.objects.exists():
                self.stdout.write("Existing banners preserved.")
            else:
                for order, (title, subtitle, image) in enumerate(BANNERS, 1):
                    banner = Banner(
                        title=title, subtitle=subtitle,
                        display_order=order, is_active=True,
                    )
                    banner.image.save(image, assets.get(image), save=False)
                    banner.save()

            if BusinessHighlight.objects.exists():
                self.stdout.write("Existing business highlights preserved.")
            else:
                for order, (title, description, icon) in enumerate(HIGHLIGHTS, 1):
                    highlight = BusinessHighlight(
                        title=title, description=description,
                        display_order=order, is_active=True,
                    )
                    highlight.icon.save(icon, assets.get(icon), save=False)
                    highlight.save()

            for title, slug, body in PAGES:
                ContentPage.objects.get_or_create(
                    slug=slug,
                    defaults={"title": title, "body": body, "is_published": True},
                )

        self.stdout.write(self.style.SUCCESS(
            "Demo storefront content ready. Existing content was not overwritten. "
            "Unverified testimonials and certification marks were not seeded."
        ))
