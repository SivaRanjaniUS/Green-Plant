from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from django.views.decorators.cache import never_cache

from accounts.customer_models import Address
from shopping import services as shopping
from . import checkout_services as service
from .checkout_forms import CheckoutForm
from .order_models import Order, ShippingSettings


def _back(mode, rows):
    if mode == Order.Source.BUY_NOW and rows:
        return reverse("catalog:product_detail", args=[rows[0]["product"].slug])
    return reverse("shopping:cart" if mode == Order.Source.CART else "catalog:shop")


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def checkout(request):
    mode = service.mode_of(request)
    # Opportunistic cleanup complements the management command.
    service.release_expired_orders()
    existing = service.pending_order(request.user, mode)
    if existing:
        # An unpaid reservation can be resumed from its own page, not duplicated.
        messages.info(request, "You have an unpaid order. Continue payment or cancel it to review your current selection.")
        return redirect(reverse("orders:detail", kwargs={"public_id": existing.public_id}) + "?resume_checkout=1")

    rows = shopping.checkout_rows(request, mode)
    if not rows or not all(row["valid"] for row in rows):
        messages.error(request, "Please select available products and valid quantities before checkout.")
        return redirect(_back(mode, rows))

    settings = ShippingSettings.current()
    subtotal, shipping_amount, total = service.totals(rows, settings)
    addresses = list(Address.objects.filter(user=request.user, country="India"))
    selected_id = request.GET.get("address", "")
    address = next((a for a in addresses if str(a.pk) == selected_id), addresses[0] if addresses else None)
    signed_quote = service.issue_quote(request.user, mode, rows, settings)
    if request.method == "POST":
        form = CheckoutForm(request.POST, user=request.user)
        if form.is_valid():
            try:
                order, created = service.create_order(request, mode, form.cleaned_data["quote"],
                    form.cleaned_data["address"].pk, form.cleaned_data["alternative_phone"])
            except service.CheckoutError as error:
                messages.error(request, str(error))
                return redirect(service.checkout_url(mode))
            messages.success(request, "Order created. Inventory reserved for payment." if created else "Existing order found.")
            return redirect("orders:detail", public_id=order.public_id)
    else:
        form = CheckoutForm(user=request.user, initial={"address": address.pk if address else None,
                                                        "quote": signed_quote})

    return render(request, "orders/checkout.html", {
        "form": form, "rows": rows, "subtotal": subtotal, "shipping_amount": shipping_amount,
        "total": total, "shipping_settings": settings, "mode": mode,
        "addresses": addresses, "selected_address": str(form["address"].value() or ""),
        "back_url": _back(mode, rows),
    })


@login_required
@never_cache
@require_GET
def order_list(request):
    service.release_expired_orders()
    page = Paginator(Order.objects.filter(user=request.user).select_related("payment_attempt"), 10).get_page(request.GET.get("page"))
    return render(request, "orders/order_list.html", {"page_obj": page})


@login_required
@never_cache
@require_GET
def order_detail(request, public_id):
    order = get_object_or_404(Order, public_id=public_id, user=request.user)
    service.expire_unstarted_order(order.pk)
    order.refresh_from_db()
    response = render(request, "orders/order_detail.html", {"order": order,
        "resume_checkout": request.GET.get("resume_checkout") == "1"})
    # Scope the external payment popup exception to the awaiting-payment page.
    if order.status == Order.Status.AWAITING_PAYMENT:
        response["Cross-Origin-Opener-Policy"] = "same-origin-allow-popups"
    return response


@login_required
@never_cache
@require_POST
def cancel_unpaid(request, public_id):
    order = get_object_or_404(Order, public_id=public_id, user=request.user)
    resume = request.POST.get("resume_checkout") == "1"
    try:
        cancelled = service.cancel_unstarted_order(order.pk, request.user)
    except service.CheckoutError:
        messages.error(request, "Unable to release inventory. Please contact support.")
        return redirect("orders:detail", public_id=order.public_id)
    if cancelled:
        messages.success(request, "Unpaid order cancelled. Your reserved stock has been released.")
        if resume:
            # Preserve the most recent Buy Now selection and never create an order here.
            return redirect(service.checkout_url(order.source))
        return redirect("orders:list")
    messages.warning(request, "This order cannot be cancelled because payment has started or the order is already closed.")
    return redirect("orders:detail", public_id=order.public_id)
