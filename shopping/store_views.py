from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from . import services


def return_to(request, fallback):
    destination = request.POST.get("next", "")
    if destination.startswith("/") and not destination.startswith("//") and url_has_allowed_host_and_scheme(
        destination, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(destination)
    return redirect(fallback)


@require_GET
def cart(request):
    rows = services.cart_rows(request)
    return render(request, "shopping/cart.html", {
        "rows": rows, "subtotal": services.cart_total(rows),
        "can_checkout": bool(rows) and all(row["valid"] for row in rows),
    })


@require_GET
def wishlist(request):
    return render(request, "shopping/wishlist.html", {"rows": services.wishlist_rows(request)})


@require_POST
def cart_add(request, product_id):
    try:
        services.change_cart(request, product_id, request.POST.get("quantity", "1"))
        messages.success(request, "Product added to your cart.")
    except services.ShoppingError as error:
        messages.error(request, str(error))
    return return_to(request, "shopping:cart")


@require_POST
def cart_update(request, product_id):
    error = ""
    try:
        if request.POST.get("quantity") == "0":
            services.remove_cart(request, product_id)
        else:
            services.change_cart(request, product_id, request.POST.get("quantity"), replace=True)
    except services.ShoppingError as exc:
        error = str(exc)

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        rows = services.cart_rows(request)
        selected = next((row for row in rows if row["product"].pk == product_id), None)
        return JsonResponse({
            "success": not error,
            "message": error or "Cart updated.",
            "quantity": selected["quantity"] if selected else 0,
            "available": selected["available"] if selected else 0,
            "selected_valid": selected["valid"] if selected else True,
            "line_total": format(selected["line_total"], ".2f") if selected else "0.00",
            "subtotal": format(services.cart_total(rows), ".2f"),
            "cart_count": sum(row["quantity"] for row in rows),
            "can_checkout": bool(rows) and all(row["valid"] for row in rows),
        }, status=400 if error else 200)

    if error:
        messages.error(request, error)
    else:
        messages.success(request, "Cart quantity updated.")
    return return_to(request, "shopping:cart")


@require_POST
def cart_remove(request, product_id):
    services.remove_cart(request, product_id)
    messages.success(request, "Product removed from your cart.")
    return redirect("shopping:cart")


@require_POST
def wishlist_add(request, product_id):
    try:
        services.set_wishlist(request, product_id, add=True)
        messages.success(request, "Product saved to your wishlist.")
    except services.ShoppingError as error:
        messages.error(request, str(error))
    return return_to(request, "shopping:wishlist")


@require_POST
def wishlist_remove(request, product_id):
    services.set_wishlist(request, product_id, add=False)
    messages.success(request, "Product removed from your wishlist.")
    return return_to(request, "shopping:wishlist")


@require_POST
def buy_now(request, product_id):
    try:
        services.set_buy_now(request, product_id, request.POST.get("quantity", "1"))
    except services.ShoppingError as error:
        messages.error(request, str(error))
        return return_to(request, "catalog:shop")
    return redirect(reverse("shopping:checkout") + "?mode=buy-now")


@login_required
@require_GET
def checkout(request):
    # Checkout entry point. The orders module will replace this review page
    # with shipping, order creation and payment in the next milestone.
    mode = "buy-now" if request.GET.get("mode") == "buy-now" else "cart"
    rows = services.checkout_rows(request, mode)
    if not rows or not all(row["valid"] for row in rows):
        messages.error(request, "Please select available products and valid quantities before checkout.")
        return redirect("shopping:cart" if mode == "cart" else "catalog:shop")
    return render(request, "shopping/checkout_review.html", {
        "rows": rows, "subtotal": services.cart_total(rows), "mode": mode,
    })
