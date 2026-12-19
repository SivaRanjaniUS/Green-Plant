"""Surgical integration of Sessions 15–16; validate all markers before writes."""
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
    return updates.get(path, path.read_text(encoding="utf-8-sig"))


def write(relative, source):
    path = ROOT / relative
    if path.suffix == ".py":
        ast.parse(source, filename=str(path))
    if source != path.read_text(encoding="utf-8-sig"):
        updates[path] = source


def append_once(relative, snippet, marker):
    source = read(relative)
    if marker not in source:
        write(relative, source.rstrip() + "\n\n" + snippet + "\n")


def replace_once(relative, pattern, replacement, marker):
    source = read(relative)
    if marker in source:
        return
    updated, count = re.subn(pattern, lambda match: replacement(match) if callable(replacement) else replacement, source, flags=re.M | re.S)
    if count != 1:
        raise SystemExit(f"Could not identify exactly one integration point in {relative}; no existing files changed.")
    write(relative, updated)


append_once("shopping/models.py",
            "from .cart_models import Cart, CartItem, WishlistItem, GuestMerge",
            "from .cart_models import Cart, CartItem, WishlistItem, GuestMerge")
append_once("shopping/admin.py", "from . import cart_admin", "from . import cart_admin")
append_once("config/urls.py", 'urlpatterns += [path("shopping/", include("shopping.urls"))]', 'include("shopping.urls")')

replace_once("config/settings.py",
             r'^([ \t]*)(["\'])core\.context_processors\.site_settings\2,',
             lambda m: m.group(0) + '\n' + m.group(1) + '"shopping.context_processors.shopping_summary",',
             "shopping.context_processors.shopping_summary")

replace_once("accounts/views.py",
             r'^([ \t]*)self\.request\.session\.pop\((["\'])auth_next\2,\s*None\)',
             lambda m: m.group(0) + "\n" + m.group(1) + "from shopping.services import merge_guest_shopping\n" + m.group(1) + "merge_guest_shopping(self.request)",
             "merge_guest_shopping(self.request)")

relative = "accounts/customer_views.py"
source = read(relative)
if "def profile_edit(" not in source:
    tree = ast.parse(source)
    funcs = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "profile"]
    if len(funcs) != 1:
        raise SystemExit("Could not locate existing profile view; no existing files changed.")
    node = funcs[0]
    start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
    end = node.end_lineno
    new_profile = '''@login_required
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
'''
    lines = source.splitlines(keepends=True)
    write(relative, "".join(lines[:start]) + new_profile + "".join(lines[end:]))

replace_once("accounts/customer_urls.py",
             r'([ \t]*path\("profile/",\s*views\.profile,\s*name="profile"\),)',
             lambda m: m.group(0) + '\n    path("profile/edit/", views.profile_edit, name="profile_edit"),',
             'name="profile_edit"')
replace_once("accounts/test_customer.py",
             r'self\.client\.post\(reverse\("accounts:profile"\),',
             'self.client.post(reverse("accounts:profile_edit"),',
             'self.client.post(reverse("accounts:profile_edit"),')

relative = "templates/base.html"
replace_once(relative,
             r'<link\b[^>]*href="\{% static \'css/storefront\.css\' %\}"[^>]*>',
             lambda m: m.group(0) + '''
    <link rel="stylesheet" href="{% static 'css/shopping.css' %}">
    <script defer src="{% static 'js/shopping.js' %}"></script>''',
             "css/shopping.css")
replace_once(relative,
             r'<div class="dropdown account-dropdown">',
             lambda m: m.group(0) + '''
                        <p class="shopping-account-type">{% if user.is_superuser %}Administrator{% elif user.is_staff %}Staff{% else %}Customer{% endif %}</p>''',
             'class="shopping-account-type"')
replace_once(relative,
             r'<button\b(?=[^>]*aria-label="Wishlist \(coming soon\)")[^>]*>.*?</button>',
             '''<a class="icon-button shopping-icon" href="{% url 'shopping:wishlist' %}" aria-label="Wishlist, {{ wishlist_count }} items">
                    <img src="{% static 'img/ui/heart.png' %}" alt="">
                    {% if wishlist_count %}<span class="shopping-count">{{ wishlist_count }}</span>{% endif %}
                </a>''',
             "{% url 'shopping:wishlist' %}")
replace_once(relative,
             r'<button\b(?=[^>]*aria-label="Cart \(coming soon\)")[^>]*>.*?</button>',
             '''<a class="icon-button shopping-icon" href="{% url 'shopping:cart' %}" aria-label="Cart, {{ cart_count }} items">
                    <img src="{% static 'img/ui/cart.png' %}" alt="">
                    {% if cart_count %}<span class="shopping-count">{{ cart_count }}</span>{% endif %}
                </a>''',
             "{% url 'shopping:cart' %}")
replace_once(relative,
             r'\{% endwith %\}(?=\s*<button class="menu-button")',
             '''{% if namespace == "shopping" %}
                                {% if request.resolver_match.url_name == "cart" or request.resolver_match.url_name == "wishlist" %}
                                <input type="hidden" name="next" value="{{ request.get_full_path }}">
                                {% endif %}
                            {% endif %}
                            {% endwith %}''',
             'namespace == "shopping"')

relative = "templates/catalog/product_list.html"
source = read(relative)
if 'class="stage-notice"' in source:
    updated, count = re.subn(r'\{% if page_obj %\}\s*<p class="stage-notice">.*?</p>\s*\{% endif %\}', '', source, flags=re.S)
    if count != 1:
        raise SystemExit("Could not locate the temporary catalogue notice; no existing files changed.")
    write(relative, updated)
replace_once(relative, r'<button\b(?=[^>]*class="wishlist-button")[^>]*>.*?</button>',
             '{% include "shopping/wishlist_button.html" with product=product %}',
             'shopping/wishlist_button.html')
replace_once(relative, r'<div class="product-actions">\s*<button\b[^>]*>BUY NOW</button>\s*<button\b[^>]*>ADD TO CART</button>\s*</div>',
             '{% include "shopping/catalog_actions.html" with product=product %}',
             "shopping/catalog_actions.html")

if not updates:
    print("Shopping integration already completed.")
else:
    backup = Path(tempfile.mkdtemp(prefix="greenplant_shopping_backup_"))
    for path in updates:
        original = backup / path.relative_to(ROOT)
        original.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, original)
    for path, content in updates.items():
        path.write_text(content, encoding="utf-8")
        print("Updated:", path.relative_to(ROOT))
    print("Original files backed up to:", backup)
