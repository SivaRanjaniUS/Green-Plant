"""Connect new checkout/order files to the existing Green Plant project."""
import ast
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "manage.py").is_file():
    raise SystemExit("Extract into the Green-Plant project root first.")
updates = {}


def read(relative):
    path = ROOT / relative
    return updates[path] if path in updates else path.read_text(encoding="utf-8-sig")


def write(relative, content):
    path = ROOT / relative
    if path.suffix == ".py":
        ast.parse(content, filename=str(path))
    if content != path.read_text(encoding="utf-8-sig"):
        updates[path] = content


def append_once(relative, marker, snippet):
    source = read(relative)
    if marker not in source:
        write(relative, source.rstrip() + "\n\n" + snippet + "\n")


def replace_once(relative, pattern, replacement, marker):
    source = read(relative)
    if marker in source:
        return
    updated, count = re.subn(pattern, lambda m: replacement(m) if callable(replacement) else replacement,
                             source, flags=re.M | re.S)
    if count != 1:
        raise SystemExit(f"Cannot identify exactly one integration point in {relative}. No existing files changed.")
    write(relative, updated)


append_once("orders/models.py", "from .order_models import",
            "from .order_models import ShippingSettings, Order, OrderItem, StockReservation, InventoryMovement, OrderStatusHistory")
append_once("orders/admin.py", "from . import order_admin", "from . import order_admin")
append_once("config/urls.py", 'include("orders.urls")', 'urlpatterns += [path("orders/", include("orders.urls"))]')

replace_once("shopping/urls.py", r'from \. import store_views as views',
             'from . import store_views as views\nfrom orders import checkout_views', 'from orders import checkout_views')
replace_once("shopping/urls.py", r'path\("checkout/",\s*views\.checkout,\s*name="checkout"\)',
             'path("checkout/", checkout_views.checkout, name="checkout")', 'checkout_views.checkout')
# Remove the obsolete placeholder to leave a single checkout implementation.
source = read("shopping/store_views.py")
tree = ast.parse(source)
old = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "checkout"]
if old:
    node = old[0]
    if len(old) != 1 or "checkout_review.html" not in ast.get_source_segment(source, node):
        raise SystemExit("Unexpected existing checkout view. No existing files changed.")
    start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
    lines = source.splitlines(keepends=True)
    write("shopping/store_views.py", ("".join(lines[:start]) + "".join(lines[node.end_lineno:])).rstrip() + "\n")

replace_once("templates/base.html", r'<a\s+href="\{%\s*url\s+\'accounts:addresses\'\s*%\}"[^>]*>\s*Saved Addresses\s*</a>',
             lambda m: m.group(0) + '\n                        <a href="{% url \'orders:list\' %}">My Orders</a>',
             "{% url 'orders:list' %}")
replace_once("templates/accounts/profile.html", r'<a\s+href="\{%\s*url\s+\'accounts:addresses\'\s*%\}"[^>]*>\s*Saved Addresses\s*</a>',
             lambda m: m.group(0) + '\n            <a href="{% url \'orders:list\' %}">My Orders</a>',
             "{% url 'orders:list' %}")

# Add a tightly scoped return path for address creation/editing from checkout.
relative = "accounts/customer_views.py"
replace_once(relative, r'from django\.shortcuts import get_object_or_404, redirect, render',
             'from django.shortcuts import get_object_or_404, redirect, render\nfrom django.urls import reverse',
             'from django.urls import reverse')
replace_once(relative, r'^def address_form\(request, pk=None\):',
             '''def address_form(request, pk=None):
    checkout_mode = request.POST.get("checkout_mode", "") if request.method == "POST" else request.GET.get("checkout", "")
    if checkout_mode not in ("cart", "buy-now"):
        checkout_mode = ""
    checkout_return = reverse("shopping:checkout") + "?mode=" + checkout_mode if checkout_mode else ""''',
             'checkout_return = reverse("shopping:checkout")')
replace_once(relative, r'(messages\.success\(request, "Address saved successfully\."\)\n)([ \t]+)return redirect\("accounts:addresses"\)',
             lambda m: m.group(1) + m.group(2) + 'if checkout_return:\n' + m.group(2) +
             '    return redirect(checkout_return + "&address=" + str(new_address.pk))\n' +
             m.group(2) + 'return redirect("accounts:addresses")',
             'return redirect(checkout_return + "&address="')
replace_once(relative, r'("cancel_url_name": "accounts:addresses",)',
             lambda m: m.group(0) + '\n        "checkout_mode": checkout_mode,\n        "checkout_return": checkout_return,',
             '"checkout_return": checkout_return')
relative = "templates/accounts/customer_form.html"
replace_once(relative, r'\{% csrf_token %\}',
             '''{% csrf_token %}
        {% if checkout_mode %}<input type="hidden" name="checkout_mode" value="{{ checkout_mode }}">{% endif %}''',
             'name="checkout_mode"')
replace_once(relative, r'href="\{% url cancel_url_name %\}"',
             'href="{% if checkout_return %}{{ checkout_return }}{% else %}{% url cancel_url_name %}{% endif %}"',
             '{% if checkout_return %}')

# Expired unstarted reservations should also become available while browsing.
# Lazy querysets are evaluated after this cleanup; no automatic release of in-flight payments.
for relative, functions in [
    ("catalog/views.py", ["render_products"]),
    ("core/views.py", ["home"]),
    ("shopping/store_views.py", ["cart", "cart_add", "cart_update", "buy_now"]),
]:
    for name in functions:
        source = read(relative)
        tree = ast.parse(source)
        nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
        if len(nodes) != 1:
            raise SystemExit(f"Cannot locate {name} in {relative}. No existing files changed.")
        node = nodes[0]
        if "release_expired_orders()" in ast.get_source_segment(source, node):
            continue
        first = node.body[0]
        # Keep a possible function docstring as the first statement.
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            first = node.body[1]
        lines = source.splitlines(keepends=True)
        pos = first.lineno - 1
        indent = " " * first.col_offset
        lines[pos:pos] = [indent + "from orders.checkout_services import release_expired_orders\n",
                          indent + "release_expired_orders()\n"]
        write(relative, "".join(lines))

if updates:
    backup = Path(tempfile.mkdtemp(prefix="greenplant_orders_backup_"))
    for path in updates:
        destination = backup / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    for path, content in updates.items():
        path.write_text(content, encoding="utf-8")
        print("Updated:", path.relative_to(ROOT))
    print("Original files backed up to:", backup)
else:
    print("Order integration already completed.")
