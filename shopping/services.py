"""Server-authoritative cart quantities, session data, and login merge."""
from decimal import Decimal
from uuid import UUID, uuid4

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction

from catalog.models import Product
from .cart_models import Cart, CartItem, GuestMerge, WishlistItem

GUEST_CART = "gp_guest_cart"
GUEST_WISHLIST = "gp_guest_wishlist"
MERGE_TOKEN = "gp_guest_merge_token"
BUY_NOW = "gp_buy_now"
MAX_QUANTITY = 999
MAX_CART_LINES = 50
MAX_WISHLIST_LINES = 100


class ShoppingError(ValueError):
    pass


def parse_quantity(value):
    try:
        quantity = int(value)
    except (TypeError, ValueError, OverflowError):
        raise ShoppingError("Enter a valid quantity.")
    if not 1 <= quantity <= MAX_QUANTITY:
        raise ShoppingError(f"Quantity must be between 1 and {MAX_QUANTITY}.")
    return quantity


def _product_id(value):
    try:
        number = int(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if 0 < number <= 2**63 - 1 else None


def guest_cart(request):
    raw = request.session.get(GUEST_CART, {})
    result = {}
    if isinstance(raw, dict):
        for key, value in list(raw.items())[:MAX_CART_LINES]:
            product_id = _product_id(key)
            if product_id:
                try:
                    result[str(product_id)] = parse_quantity(value)
                except ShoppingError:
                    continue
    return result


def guest_wishlist(request):
    raw = request.session.get(GUEST_WISHLIST, [])
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(pk for value in raw[:MAX_WISHLIST_LINES]
                             if (pk := _product_id(value)) is not None))


def _ensure_merge_token(request):
    try:
        return UUID(str(request.session.get(MERGE_TOKEN)))
    except (ValueError, TypeError, AttributeError):
        token = uuid4()
        request.session[MERGE_TOKEN] = str(token)
        return token


def products_with_details():
    return Product.objects.select_related("product_type", "product_type__category").prefetch_related("images")


def is_visible(product):
    return product.is_active and product.product_type.is_active and product.product_type.category.is_active


def allowed_quantity(product):
    return min(MAX_QUANTITY, product.available_stock) if is_visible(product) else 0


def _get_product(product_id):
    return products_with_details().filter(pk=product_id).first()


def _lock_customer(user):
    get_user_model().objects.select_for_update().get(pk=user.pk)


def quantity_for_product(request, product_id):
    if request.user.is_authenticated:
        return CartItem.objects.filter(cart__user=request.user, product_id=product_id).values_list("quantity", flat=True).first() or 0
    return guest_cart(request).get(str(product_id), 0)


def change_cart(request, product_id, quantity, *, replace=False):
    quantity = parse_quantity(quantity)
    if request.user.is_authenticated:
        with transaction.atomic():
            _lock_customer(request.user)
            product = _get_product(product_id)
            if product is None or not is_visible(product):
                raise ShoppingError("This product is no longer available.")
            cart, _ = Cart.objects.get_or_create(user=request.user)
            item = CartItem.objects.filter(cart=cart, product=product).first()
            if replace and item is None:
                raise ShoppingError("This product is not in your cart.")
            if item is None and cart.items.count() >= MAX_CART_LINES:
                raise ShoppingError("Your cart has reached its item limit.")
            total = quantity if replace else quantity + (item.quantity if item else 0)
            if total > allowed_quantity(product):
                raise ShoppingError(f"Only {allowed_quantity(product)} units are available.")
            CartItem.objects.update_or_create(cart=cart, product=product, defaults={"quantity": total})
            cart.save(update_fields=["updated_at"])
            return total

    data = guest_cart(request)
    key = str(product_id)
    product = _get_product(product_id)
    if product is None or not is_visible(product):
        raise ShoppingError("This product is no longer available.")
    if replace and key not in data:
        raise ShoppingError("This product is not in your cart.")
    if key not in data and len(data) >= MAX_CART_LINES:
        raise ShoppingError("Your cart has reached its item limit.")
    total = quantity if replace else data.get(key, 0) + quantity
    if total > allowed_quantity(product):
        raise ShoppingError(f"Only {allowed_quantity(product)} units are available.")
    data[key] = total
    _ensure_merge_token(request)
    request.session[GUEST_CART] = data
    return total


def remove_cart(request, product_id):
    if request.user.is_authenticated:
        with transaction.atomic():
            _lock_customer(request.user)
            CartItem.objects.filter(cart__user=request.user, product_id=product_id).delete()
    else:
        data = guest_cart(request)
        data.pop(str(product_id), None)
        request.session[GUEST_CART] = data


def set_wishlist(request, product_id, *, add):
    if request.user.is_authenticated:
        with transaction.atomic():
            _lock_customer(request.user)
            items = WishlistItem.objects.filter(user=request.user)
            if not add:
                items.filter(product_id=product_id).delete()
                return
            product = _get_product(product_id)
            if product is None or not is_visible(product):
                raise ShoppingError("This product is no longer available.")
            if not items.filter(product=product).exists() and items.count() >= MAX_WISHLIST_LINES:
                raise ShoppingError("Your wishlist has reached its item limit.")
            WishlistItem.objects.get_or_create(user=request.user, product=product)
            return

    items = guest_wishlist(request)
    if add:
        product = _get_product(product_id)
        if product is None or not is_visible(product):
            raise ShoppingError("This product is no longer available.")
        if product_id not in items:
            if len(items) >= MAX_WISHLIST_LINES:
                raise ShoppingError("Your wishlist has reached its item limit.")
            items.append(product_id)
        _ensure_merge_token(request)
    else:
        items = [pk for pk in items if pk != product_id]
    request.session[GUEST_WISHLIST] = items


def merge_guest_shopping(request):
    """Called after successful Django login. Guest session data is retained on login."""
    cart_data = guest_cart(request)
    wishlist_data = guest_wishlist(request)
    if not (cart_data or wishlist_data) or not request.user.is_authenticated:
        return
    token = _ensure_merge_token(request)
    adjusted = False

    with transaction.atomic():
        _lock_customer(request.user)
        receipt, created = GuestMerge.objects.get_or_create(token=token, defaults={"user": request.user})
        if created:
            ids = {int(key) for key in cart_data} | set(wishlist_data)
            products = products_with_details().in_bulk(ids)
            if cart_data:
                cart, _ = Cart.objects.get_or_create(user=request.user)
                existing = {item.product_id: item for item in CartItem.objects.filter(cart=cart)}
                for key, quantity in cart_data.items():
                    pk = int(key)
                    product = products.get(pk)
                    item = existing.get(pk)
                    if product is None or allowed_quantity(product) == 0:
                        adjusted = True
                        continue
                    if item is None and len(existing) >= MAX_CART_LINES:
                        adjusted = True
                        continue
                    wanted = quantity + (item.quantity if item else 0)
                    total = min(wanted, allowed_quantity(product))
                    if total != wanted:
                        adjusted = True
                    item, _ = CartItem.objects.update_or_create(cart=cart, product_id=pk, defaults={"quantity": total})
                    existing[pk] = item
                cart.save(update_fields=["updated_at"])
            existing_wishes = set(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
            for pk in wishlist_data:
                product = products.get(pk)
                if product is None or not is_visible(product):
                    adjusted = True
                    continue
                if pk not in existing_wishes and len(existing_wishes) >= MAX_WISHLIST_LINES:
                    adjusted = True
                    continue
                WishlistItem.objects.get_or_create(user=request.user, product_id=pk)
                existing_wishes.add(pk)
        elif receipt.user_id != request.user.pk:
            # A previously consumed token never transfers shopping data to a second account.
            adjusted = True

    # Clear only after the database transaction succeeded. A repeated token cannot duplicate quantities.
    for key in (GUEST_CART, GUEST_WISHLIST, MERGE_TOKEN):
        request.session.pop(key, None)
    if adjusted:
        messages.warning(request, "Some guest items could not be merged or were adjusted to available stock.")
    elif created:
        messages.success(request, "Your guest cart and wishlist have been saved to your account.")


def summary(request):
    if request.user.is_authenticated:
        wishlist_ids = list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
        quantities = dict(CartItem.objects.filter(cart__user=request.user).values_list("product_id", "quantity"))
    else:
        wishlist_ids = guest_wishlist(request)
        quantities = {int(key): quantity for key, quantity in guest_cart(request).items()}
    return {
        "wishlist_ids": set(wishlist_ids),
        "wishlist_count": len(wishlist_ids),
        "cart_count": sum(quantities.values()),
        "cart_quantities": quantities,
    }


def make_row(product, quantity):
    limit = allowed_quantity(product)
    return {
        "product": product, "quantity": quantity,
        "line_total": product.current_price * quantity,
        "visible": is_visible(product),
        "available": limit,
        "valid": quantity <= limit,
    }


def cart_rows(request):
    if request.user.is_authenticated:
        items = CartItem.objects.filter(cart__user=request.user).select_related(
            "product", "product__product_type", "product__product_type__category"
        ).prefetch_related("product__images")
        rows = [make_row(item.product, item.quantity) for item in items]
    else:
        data = guest_cart(request)
        products = products_with_details().in_bulk(int(key) for key in data)
        rows = [make_row(products[int(key)], quantity) for key, quantity in data.items() if int(key) in products]
    return rows


def wishlist_rows(request):
    if request.user.is_authenticated:
        ids = list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
    else:
        ids = guest_wishlist(request)
    products = products_with_details().in_bulk(ids)
    return [make_row(products[pk], 1) for pk in ids if pk in products]


def cart_total(rows):
    return sum((row["line_total"] for row in rows), Decimal("0.00"))


def set_buy_now(request, product_id, quantity):
    quantity = parse_quantity(quantity)
    product = _get_product(product_id)
    if product is None or quantity > allowed_quantity(product):
        raise ShoppingError("The selected quantity is not currently available.")
    request.session[BUY_NOW] = {"product_id": product_id, "quantity": quantity}


def checkout_rows(request, mode):
    if mode != "buy-now":
        return cart_rows(request)
    selection = request.session.get(BUY_NOW, {})
    if not isinstance(selection, dict):
        return []
    product_id = _product_id(selection.get("product_id"))
    try:
        quantity = parse_quantity(selection.get("quantity"))
    except ShoppingError:
        return []
    product = _get_product(product_id) if product_id else None
    return [make_row(product, quantity)] if product else []
