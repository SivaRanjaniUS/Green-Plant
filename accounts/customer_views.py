from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from .customer_forms import AddressForm, CustomerProfileForm
from .customer_models import Address


def lock_customer(user):
    # Serialize address writes for this customer in PostgreSQL.
    get_user_model().objects.select_for_update().get(pk=user.pk)


@login_required
@require_http_methods(["GET"])
def profile(request):
    return render(request, "accounts/profile.html")


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    form = CustomerProfileForm(request.POST if request.method == "POST" else None,
                               instance=request.user)
    if request.method == "POST" and form.is_valid():
        customer = form.save(commit=False)
        customer.save(update_fields=["first_name", "last_name", "phone"])
        messages.success(request, "Your profile has been updated.")
        return redirect("accounts:profile")

    return render(request, "accounts/customer_form.html", {
        "form": form, "page_title": "Edit Profile",
        "is_profile": True, "cancel_url_name": "accounts:profile",
    })


@login_required
def addresses(request):
    return render(request, "accounts/addresses.html", {
        "addresses": Address.objects.filter(user=request.user),
    })


@login_required
@require_http_methods(["GET", "POST"])
def address_form(request, pk=None):
    checkout_mode = request.POST.get("checkout_mode", "") if request.method == "POST" else request.GET.get("checkout", "")
    if checkout_mode not in ("cart", "buy-now"):
        checkout_mode = ""
    checkout_return = reverse("shopping:checkout") + "?mode=" + checkout_mode if checkout_mode else ""
    if request.method == "POST":
        with transaction.atomic():
            lock_customer(request.user)
            owned = Address.objects.filter(user=request.user)
            address = get_object_or_404(owned, pk=pk) if pk else None
            form = AddressForm(request.POST, instance=address)

            if form.is_valid():
                new_address = form.save(commit=False)
                new_address.user = request.user

                make_default = (
                    new_address.is_default or form.cleaned_data["make_default"]
                    or not owned.filter(is_default=True).exists()
                )
                if make_default:
                    owned.exclude(pk=new_address.pk).filter(is_default=True).update(is_default=False)

                new_address.is_default = make_default
                new_address.save()
                messages.success(request, "Address saved successfully.")
                if checkout_return:
                    return redirect(checkout_return + "&address=" + str(new_address.pk))
                return redirect("accounts:addresses")
    else:
        address = get_object_or_404(Address, pk=pk, user=request.user) if pk else None
        form = AddressForm(instance=address, initial={"make_default": bool(address and address.is_default)})

    return render(request, "accounts/customer_form.html", {
        "form": form,
        "page_title": "Edit Address" if pk else "Add Address",
        "cancel_url_name": "accounts:addresses",
        "checkout_mode": checkout_mode,
        "checkout_return": checkout_return,
    })


@login_required
@require_POST
def address_default(request, pk):
    with transaction.atomic():
        lock_customer(request.user)
        owned = Address.objects.filter(user=request.user)
        address = get_object_or_404(owned, pk=pk)
        owned.exclude(pk=pk).filter(is_default=True).update(is_default=False)
        address.is_default = True
        address.save(update_fields=["is_default", "updated_at"])

    messages.success(request, "Default address updated.")
    return redirect("accounts:addresses")


@login_required
@require_http_methods(["GET", "POST"])
def address_delete(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            lock_customer(request.user)
            owned = Address.objects.filter(user=request.user)
            address = get_object_or_404(owned, pk=pk)
            address.delete()
            if not owned.filter(is_default=True).exists():
                replacement = owned.order_by("pk").first()
                if replacement:
                    replacement.is_default = True
                    replacement.save(update_fields=["is_default", "updated_at"])

        messages.success(request, "Address removed.")
        return redirect("accounts:addresses")

    address = get_object_or_404(Address, pk=pk, user=request.user)
    return render(request, "accounts/address_delete.html", {"address": address})
