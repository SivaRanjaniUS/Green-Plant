from django.db import models
from django.db.models import Q, F
from django.core.exceptions import ValidationError

from core.validators import validate_image_upload


class Category(models.Model):

    name = models.CharField(max_length=100, unique=True)

    slug = models.SlugField(max_length=120, unique=True)

    image = models.ImageField(
        upload_to="categories/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    icon = models.ImageField(
        upload_to="category-icons/",
        max_length=255,
        blank=True,
        validators=[validate_image_upload]
    )

    display_order = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:

        verbose_name_plural = "Categories"

        ordering = ["display_order", "id"]

    def __str__(self):
        return self.name


class ProductType(models.Model):

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="product_types"
    )

    name = models.CharField(max_length=100)

    slug = models.SlugField(max_length=120)

    display_order = models.PositiveIntegerField(default=0)

    is_active = models.BooleanField(default=True)

    class Meta:

        ordering = ["display_order", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["category", "slug"],
                name="unique_product_type_per_category"
            )
        ]

    def __str__(self):
        return f"{self.category.name} - {self.name}"


class Product(models.Model):

    product_type = models.ForeignKey(
        ProductType,
        on_delete=models.PROTECT,
        related_name="products"
    )

    name = models.CharField(max_length=200)

    slug = models.SlugField(max_length=220, unique=True)

    sku = models.CharField(
        max_length=50,
        unique=True,
        verbose_name="SKU"
    )

    description = models.TextField(blank=True)

    size_label = models.CharField(max_length=100)

    price = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )

    sale_price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )

    stock_on_hand = models.PositiveIntegerField(default=0)

    reserved_quantity = models.PositiveIntegerField(default=0)

    low_stock_threshold = models.PositiveIntegerField(default=5)

    is_active = models.BooleanField(default=True)

    is_best_seller = models.BooleanField(default=False)

    is_top_rated = models.BooleanField(default=False)

    rating_evidence = models.TextField(
        blank=True,
        help_text="Private evidence supporting top-rated classification."
    )

    display_order = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:

        ordering = ["display_order", "id"]

        constraints = [

            models.CheckConstraint(
                condition=Q(price__gt=0),
                name="product_price_positive"
            ),

            models.CheckConstraint(
                condition=(
                    Q(sale_price__isnull=True)
                    | Q(
                        sale_price__gt=0,
                        sale_price__lte=F("price")
                    )
                ),
                name="product_valid_sale_price"
            ),

            models.CheckConstraint(
                condition=Q(
                    reserved_quantity__lte=F("stock_on_hand")
                ),
                name="product_valid_reserved_stock"
            ),

            models.CheckConstraint(
                condition=(
                    Q(is_top_rated=False)
                    | ~Q(rating_evidence="")
                ),
                name="product_top_rating_requires_evidence"
            ),

        ]

    @property
    def available_stock(self):

        return self.stock_on_hand - self.reserved_quantity

    @property
    def current_price(self):

        if self.sale_price is not None:
            return self.sale_price

        return self.price

    @property
    def is_in_stock(self):

        return self.available_stock > 0

    def clean(self):

        super().clean()

        if self.is_top_rated and not self.rating_evidence.strip():

            raise ValidationError({
                "rating_evidence":
                    "Rating evidence is required for top-rated products."
            })

    def __str__(self):
        return self.name


class ProductImage(models.Model):

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images"
    )

    image = models.ImageField(
        upload_to="products/",
        max_length=255,
        validators=[validate_image_upload]
    )

    alt_text = models.CharField(max_length=200, blank=True)

    is_primary = models.BooleanField(default=False)

    display_order = models.PositiveIntegerField(default=0)

    class Meta:

        ordering = ["-is_primary", "display_order", "id"]

        constraints = [

            models.UniqueConstraint(
                fields=["product"],
                condition=Q(is_primary=True),
                name="one_primary_image_per_product"
            )

        ]

    def __str__(self):
        return f"Image of {self.product.name}"