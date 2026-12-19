from pathlib import Path
import ast
root = Path(__file__).resolve().parents[1]
path = root / "orders/models.py"
source = path.read_text(encoding="utf-8-sig")
if "from .payment_models import GatewayPayment" not in source:
    source = source.rstrip() + "\n\nfrom .payment_models import GatewayPayment\n"
    ast.parse(source)
    path.write_text(source, encoding="utf-8")
print("Gateway payment transaction model connected.")
