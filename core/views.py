from django.shortcuts import render

from catalog.models import Category
from catalog.selectors import visible_products

from .models import (
    Banner,
    BusinessHighlight,
    ContentPage,
    Testimonial,
    Certification,
)


def home(request):

    from orders.checkout_services import release_expired_orders
    release_expired_orders()
    banners = list(
        Banner.objects.filter(is_active=True)[:2]
    )

    products = visible_products()

    best_sellers = products.filter(
        is_best_seller=True
    )

    top_rated = products.filter(
        is_top_rated=True
    ).exclude(rating_evidence="")

    certifications = Certification.objects.filter(
        is_active=True
    )

    return render(request, "core/home.html", {

        "hero_main": banners[0] if banners else None,

        "hero_secondary":
            banners[1] if len(banners) > 1 else None,

        "categories":
            Category.objects.filter(is_active=True),

        "best_sellers": best_sellers[:3],

        "top_rated": top_rated[:3],

        "demo_top_rated": top_rated.filter(
            rating_evidence__istartswith="DEMO:"
        ).exists(),

        "testimonials": Testimonial.objects.filter(
            is_approved=True
        )[:2],

        "highlights": BusinessHighlight.objects.filter(
            is_active=True
        ),

        "certifications": certifications,

    })


def content_page(request, slug):

    content = ContentPage.objects.filter(
        slug=slug,
        is_published=True
    ).first()

    return render(request, "core/page.html", {

        "content": content,

        "page_title":
            content.title if content else "Page unavailable",

    }, status=200 if content else 404)


def testimonials(request):

    return render(request, "core/testimonials.html", {

        "testimonials": Testimonial.objects.filter(
            is_approved=True
        ),

    })


def enquiry(request):

    return render(request, "core/page.html", {

        "page_title": "Enquiry",

        "unavailable_message":
            "The enquiry form is not yet available.",

    })