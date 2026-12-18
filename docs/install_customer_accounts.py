"""Integrate the new account module with the existing project without replacing files."""
from pathlib import Path
import ast
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "manage.py").is_file():
    raise SystemExit("Extract the package into your Green-Plant project root first.")

updates = {}
edits = {
    "accounts/models.py": "\n\n# Sessions 13-14: saved addresses\nfrom .customer_models import Address\n",
    "accounts/admin.py": "\n\n# Sessions 13-14: read-only staff address access\nfrom . import customer_admin\n",
    "accounts/urls.py": "\n\n# Sessions 13-14: customer account pages\nfrom .customer_urls import urlpatterns as customer_urlpatterns\nurlpatterns += customer_urlpatterns\n",
}

for relative, snippet in edits.items():
    path = ROOT / relative
    source = path.read_text(encoding="utf-8-sig")
    marker = snippet.strip().splitlines()[-1]
    if marker not in source:
        updated = source.rstrip() + snippet
        ast.parse(updated, filename=str(path))
        updates[path] = updated

base = ROOT / "templates/base.html"
source = base.read_text(encoding="utf-8-sig")
if "{% url 'accounts:profile' %}" not in source and "{% url 'accounts:addresses' %}" not in source:
    marker = '<div class="dropdown account-dropdown">'
    if source.count(marker) != 1:
        raise SystemExit("Could not uniquely find the account dropdown. No existing files changed.")
    updated = source.replace(marker, marker + '''
                        <a href="{% url 'accounts:profile' %}">My Profile</a>
                        <a href="{% url 'accounts:addresses' %}">Saved Addresses</a>
''', 1)
    updates[base] = updated
elif ("{% url 'accounts:profile' %}" in source) != ("{% url 'accounts:addresses' %}" in source):
    raise SystemExit("Only one customer link exists. Check the account dropdown manually.")

if not updates:
    print("Customer account integration already completed.")
else:
    backup = Path(tempfile.mkdtemp(prefix="greenplant_customer_backup_"))
    for path in updates:
        destination = backup / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    for path, content in updates.items():
        path.write_text(content, encoding="utf-8")
        print("Updated:", path.relative_to(ROOT))
    print("Original files backed up to:", backup)
