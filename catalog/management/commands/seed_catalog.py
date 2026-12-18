"""Seed the Green Plant training catalogue from the supplied design asset pack.

Use only for demonstration data. Existing product prices, stock, edited names,
and uploaded images are preserved. No real ratings or medical claims are seeded.
"""

from pathlib import Path
from zipfile import ZipFile, is_zipfile

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from catalog.models import Category, ProductType, Product, ProductImage
from core.validators import validate_image_upload


# Name, slug, category illustration, dropdown icon.
CATEGORIES = [
    ("Hair Care", "hair-care", "hair care products animation.png", "hair care icon.png"),
    ("Skin Care", "skin-care", "rose petals animation.png", "skin care icon.png"),
    ("Baby Care", "baby-care", "baby products-animation.png", "baby care icon.png"),
    ("Oral Care", "oral-care", "Oral care tooth brush image.png", "Oral care icon.png"),
    ("Edible Oils", "edible-oils", "edible oil animation.png", "edible oil icon.png"),
    ("Herbal Products", "herbal-products", "Herbal products animation.png", "herbal tea icon.png"),
]

# Category slug, type, SKU, display name, size, Figma price, matching image, featured.
# None means the supplied pack did not provide a reliably matching product image.
PRODUCTS = [
    ("hair-care", "Hair Oil", "GP-HC-001", "Catullus Oil", "100 ml", "100.00", "citrullus oil animation.png", True),
    ("hair-care", "Hair Oil", "GP-HC-002", "Hibiscus Oil", "100 ml", "120.00", None, False),
    ("hair-care", "Hair Oil", "GP-HC-003", "Dandruff Oil", "100 ml", "250.00", "dandruff oil animation.png", True),
    ("skin-care", "Face Pack", "GP-SC-001", "Avaram Poo Face Pack", "100 g", "100.00", None, False),
    ("skin-care", "Face Pack", "GP-SC-002", "Rose Petals Face Pack", "100 g", "120.00", None, False),
    ("skin-care", "Body Lotion", "GP-SC-003", "Almond Oil Body Lotion", "100 ml", "250.00", None, False),
    ("skin-care", "Bath Powder", "GP-SC-004", "Hibiscus Bath Powder", "100 g", "250.00", None, False),
    ("baby-care", "Baby Diaper", "GP-BC-001", "Bamboo Diaper", "XL size", "25.00", "Baby products diaper image.png", False),
    ("baby-care", "Baby Diaper", "GP-BC-002", "Bamboo Diaper", "XXL size", "25.00", "Baby products diaper image.png", False),
    ("oral-care", "Tooth Brush", "GP-OC-001", "Kids Tooth Brush", "1 brush", "25.00", "Oral care tooth brush image.png", False),
    ("oral-care", "Tooth Powder", "GP-OC-002", "Tooth Powder", "100 g", "70.00", "tooth powder image.png", False),
    ("edible-oils", "Edible Oil", "GP-EO-001", "Pure Sesame Oil", "100 ml", "100.00", "sesame iol image.png", False),
    ("edible-oils", "Edible Oil", "GP-EO-002", "Pure Coconut Oil", "100 g", "120.00", "pure coconut oil image.png", False),
    ("edible-oils", "Edible Oil", "GP-EO-003", "Castor Oil", "100 ml", "250.00", "Castor oil image.png", False),
    ("herbal-products", "Herbal Tea", "GP-HT-001", "Avaram Poo Tea", "100 g", "100.00", "Herbal products animation.png", True),
    ("herbal-products", "Herbal Tea", "GP-HT-002", "Rose Petals Tea", "100 g", "120.00", None, False),
]


class AssetSource:
    """Find the original names inside a ZIP or extracted asset folder."""

    def __init__(self, source):
        self.source = Path(source)
        self.archive = None
        self.index = {}

    def __enter__(self):
        if self.source.is_dir():
            for path in self.source.rglob("*"):
                if path.is_file():
                    self.index.setdefault(path.name, []).append(path)
        elif self.source.is_file() and is_zipfile(self.source):
            self.archive = ZipFile(self.source)
            for member in self.archive.infolist():
                if not member.is_dir():
                    name = Path(member.filename).name
                    self.index.setdefault(name, []).append(member)
        else:
            raise CommandError("Assets must be the original ZIP or an extracted image folder.")
        return self

    def __exit__(self, *args):
        if self.archive is not None:
            self.archive.close()

    def get(self, name):
        matches = self.index.get(name, [])
        if len(matches) != 1:
            reason = "not found" if not matches else "ambiguous duplicate filename"
            raise CommandError(f"Asset {name!r}: {reason}.")
        match = matches[0]
        size_limit = 8 * 1024 * 1024
        size = match.file_size if self.archive else match.stat().st_size
        if size > size_limit:
            raise CommandError(f"Asset {name!r} exceeds the 8 MB upload limit.")
        raw = self.archive.read(match) if self.archive else match.read_bytes()
        file = ContentFile(raw, name=name)
        validate_image_upload(file)
        return file


class Command(BaseCommand):
    help = "Populate the Green Plant demonstration catalogue from the supplied images."

    def add_arguments(self, parser):
        parser.add_argument(
            "--assets", required=True,
            help="Path to the original ZIP or the extracted assets directory.",
        )

    def save_image(self, instance, field_name, name, assets):
        field = getattr(instance, field_name)
        if field or not name:
            return False

        # The storage backend determines where the bytes are saved.
        field.save(name, assets.get(name), save=False)
        instance.save(update_fields=[field_name])
        return True

    def handle(self, *args, **options):

        with AssetSource(options["assets"]) as assets:
            # Validate referenced files before making any database changes.
            names = {name for _, _, image, icon in CATEGORIES for name in (image, icon)}
            names.update(row[6] for row in PRODUCTS if row[6])

            for name in sorted(names):
                assets.get(name)

            category_map = {}
            created_products = 0
            existing_products = 0
            uploaded_images = 0
            missing_images = []

            for position, (name, slug, image, icon) in enumerate(CATEGORIES, 1):

                category, _ = Category.objects.get_or_create(
                    slug=slug,
                    defaults={
                        "name": name,
                        "display_order": position,
                        "is_active": True,
                    },
                )

                uploaded_images += self.save_image(category, "image", image, assets)
                uploaded_images += self.save_image(category, "icon", icon, assets)
                category_map[slug] = category

            for position, row in enumerate(PRODUCTS, 1):

                category_slug, type_name, sku, name, size, price, photo, featured = row
                category = category_map[category_slug]

                product_type, _ = ProductType.objects.get_or_create(
                    category=category,
                    slug=slugify(type_name),
                    defaults={
                        "name": type_name,
                        "is_active": True,
                    },
                )

                product, created = Product.objects.get_or_create(
                    sku=sku,
                    defaults={
                        "product_type": product_type,
                        "name": name,
                        "slug": slugify(f"{name}-{size}"),
                        "size_label": size,
                        "description": (
                            f"{name} — {size}. Product ingredients, usage and "
                            "other details are subject to business confirmation."
                        ),
                        "price": price,
                        "stock_on_hand": 10,
                        "is_active": True,
                        "is_best_seller": featured,
                        "display_order": position,
                    },
                )

                created_products += int(created)
                existing_products += int(not created)

                if photo and not product.images.exists():

                    picture = ProductImage(
                        product=product,
                        alt_text=f"{product.name} — {product.size_label}",
                        is_primary=True,
                    )

                    picture.image.save(photo, assets.get(photo), save=False)
                    picture.save()
                    uploaded_images += 1

                if not product.images.exists():
                    missing_images.append(product.sku)

                self.stdout.write(f"{'Created' if created else 'Kept'}: {product.sku} — {product.name}")

        self.stdout.write(self.style.SUCCESS(
            f"Catalogue ready: {created_products} new products, "
            f"{existing_products} existing products preserved, "
            f"{uploaded_images} images uploaded."
        ))

        if missing_images:
            self.stdout.write(self.style.WARNING(
                "Products requiring a fallback or verified image: " + ", ".join(missing_images)
            ))

        self.stdout.write(
            "Demo stock is 10 per newly created product. Existing stock and prices "
            "were not overwritten. Top-rated claims were not seeded."
        )
