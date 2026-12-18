from .models import Product


def visible_products():
    """Only show products whose entire catalogue hierarchy is active."""
    return Product.objects.filter(
        is_active=True,
        product_type__is_active=True,
        product_type__category__is_active=True,
    ).select_related(
        "product_type", "product_type__category"
    ).prefetch_related("images")
