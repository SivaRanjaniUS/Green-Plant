"""Install model/admin imports and environment configuration without overwriting existing settings."""
import ast
from pathlib import Path
root = Path(__file__).resolve().parents[1]
if not (root / "manage.py").is_file():
    raise SystemExit("Extract the payment ZIP into Green-Plant first.")
updates = {
    "orders/models.py": ("from .payment_models import PaymentAttempt", "from .payment_models import PaymentAttempt"),
    "orders/admin.py": ("from . import payment_admin", "from . import payment_admin"),
    "config/settings.py": ("# Green Plant Razorpay test configuration", """# Green Plant Razorpay test configuration
import os
from dotenv import load_dotenv
load_dotenv(BASE_DIR / ".env")
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "")"""),
}
pending = {}
for relative, (marker, snippet) in updates.items():
    path = root / relative
    original = path.read_text(encoding="utf-8-sig")
    if marker not in original:
        changed = original.rstrip() + "\n\n" + snippet + "\n"
        ast.parse(changed, filename=relative)
        pending[path] = changed
for path, text in pending.items():
    path.write_text(text, encoding="utf-8")
    print("Updated:", path.relative_to(root))
print("Payment configuration installed.")
