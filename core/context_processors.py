from django.db.models import Prefetch

from catalog.models import Category, ProductType
from .models import SiteSettings


def site_settings(request):
    settings = SiteSettings.objects.filter(pk=1).first()

    categories = Category.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            "product_types",
            queryset=ProductType.objects.filter(is_active=True),
            to_attr="active_types",
        )
    )

    return {
        "site_settings": settings or SiteSettings(),
        "nav_categories": categories,
    }
