from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Category, ProductType
from .selectors import visible_products


def render_products(request, products, page_title, search_query=""):
    from orders.checkout_services import release_expired_orders
    release_expired_orders()
    page_obj = Paginator(products, 12).get_page(request.GET.get("page"))
    return render(request, "catalog/product_list.html", {
        "page_title": page_title,
        "page_obj": page_obj,
        "search_query": search_query,
    })


def shop(request):
    return render_products(request, visible_products(), "ALL PRODUCTS")


def category_products(request, slug):
    category = get_object_or_404(Category, slug=slug, is_active=True)
    products = visible_products().filter(product_type__category=category)
    return render_products(request, products, f"{category.name.upper()} PRODUCTS" if category.name.lower() != "herbal products" else "HERBAL PRODUCTS")


def type_products(request, category_slug, type_slug):
    product_type = get_object_or_404(
        ProductType,
        category__slug=category_slug,
        category__is_active=True,
        slug=type_slug,
        is_active=True,
    )
    products = visible_products().filter(product_type=product_type)
    return render_products(request, products, product_type.name.upper())


def search(request):
    query = request.GET.get("q", "").strip()[:100]
    products = visible_products()

    # Search multiword queries across the category, type and product fields.
    words = [word for word in query.split()
             if word.lower() not in {"product", "products"}]

    for word in words:
        products = products.filter(
            Q(name__icontains=word)
            | Q(product_type__name__icontains=word)
            | Q(product_type__category__name__icontains=word)
            | Q(sku__icontains=word)
        )

    return render_products(request, products, "SEARCH RESULTS", query)


def product_detail(request, slug):
    products = visible_products().filter(slug=slug)
    product = get_object_or_404(products)
    return render_products(request, products, product.name.upper())
