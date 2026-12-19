import hashlib
import hmac
import json
from io import BytesIO
from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET

from .order_models import Order
from .payment_models import PaymentAttempt
from . import payment_services as service


def owned_order(request, public_id):
    return get_object_or_404(Order, public_id=public_id, user=request.user)


@login_required
@never_cache
@require_POST
def start(request, public_id):
    order = owned_order(request, public_id)
    try:
        return JsonResponse(service.prepare_payment(order.pk))
    except service.PaymentError as exc:
        return JsonResponse({"error": str(exc)}, status=409)


@login_required
@never_cache
@require_POST
def confirm(request, public_id):
    order = owned_order(request, public_id)
    attempt = get_object_or_404(PaymentAttempt, order=order)
    try:
        captured = service.verify_callback(attempt, request.POST.get("razorpay_order_id", ""),
                    request.POST.get("razorpay_payment_id", ""), request.POST.get("razorpay_signature", ""))
        if captured:
            messages.success(request, "Test payment confirmed. Your order has been placed.")
        else:
            messages.warning(request, "Payment is not confirmed. Check payment status before trying again.")
    except service.PaymentError as exc:
        messages.warning(request, str(exc))
    return redirect("orders:detail", public_id=public_id)


@login_required
@never_cache
@require_POST
def check_status(request, public_id):
    order = owned_order(request, public_id)
    attempt = get_object_or_404(PaymentAttempt, order=order)
    try:
        captured = service.reconcile(attempt)
        attempt.refresh_from_db()
        if captured:
            message, level = "Test payment confirmed.", messages.SUCCESS
        elif attempt.state == PaymentAttempt.State.FAILED:
            message, level = "Your last test payment failed. You may retry this order; no stock has been deducted.", messages.WARNING
        elif attempt.state == PaymentAttempt.State.REVIEW:
            message, level = "Payment requires review. Do not pay again.", messages.WARNING
        else:
            message, level = "No confirmed payment yet. If payment is in progress, check again later.", messages.INFO
        if request.headers.get("Accept") == "application/json":
            return JsonResponse({"state": attempt.state, "message": message})
        messages.add_message(request, level, message)
    except service.PaymentError as exc:
        if request.headers.get("Accept") == "application/json":
            return JsonResponse({"error": str(exc)}, status=409)
        messages.warning(request, str(exc))
    return redirect("orders:detail", public_id=public_id)


@csrf_exempt
@require_POST
def webhook(request):
    """Optional signed Razorpay test webhook; no customer session needed."""
    secret = getattr(settings, "RAZORPAY_WEBHOOK_SECRET", "")
    if not secret:
        return JsonResponse({"error": "Webhook not configured"}, status=503)
    signature = request.headers.get("X-Razorpay-Signature", "")
    expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        return JsonResponse({"error": "Invalid signature"}, status=403)
    try:
        event = json.loads(request.body)
        if event.get("event") not in ("payment.captured", "payment.failed", "payment.authorized"):
            return JsonResponse({"received": True})
        payment = event["payload"]["payment"]["entity"]
        attempt = PaymentAttempt.objects.filter(gateway_order_id=payment["order_id"]).first()
        if attempt is None:
            return JsonResponse({"error": "Unknown gateway order"}, status=404)
        # Independently fetch the current trusted capture state.
        confirmed = service.fetch_payment(payment["id"])
        if confirmed.get("id") != payment["id"]:
            return JsonResponse({"error": "Payment mismatch"}, status=400)
        service.confirm_capture(attempt.pk, confirmed)
    except (KeyError, TypeError, ValueError, AttributeError):
        return JsonResponse({"error": "Payment verification unavailable"}, status=400)
    return JsonResponse({"received": True})


@login_required
@never_cache
@require_GET
def receipt(request, public_id):
    order = owned_order(request, public_id)
    attempt = PaymentAttempt.objects.filter(order=order, state=PaymentAttempt.State.CAPTURED).first()
    if not order.paid_at or not attempt:
        raise Http404("Payment receipt is not available.")
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    buffer = BytesIO()
    document = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40)
    styles = getSampleStyleSheet()
    def p(value):
        return Paragraph(escape(str(value)), styles["BodyText"])
    story = [
        Paragraph("GREEN PLANT", styles["Title"]),
        Paragraph("TEST PAYMENT RECEIPT", styles["Heading2"]),
        p("No real money was transferred. This is not a tax invoice."),
        Spacer(1, 12), p("Receipt: R-" + order.order_number),
        p("Order: " + order.order_number),
        p("Confirmed: " + timezone.localtime(order.paid_at).strftime("%d %b %Y, %I:%M %p %Z")),
        p("Razorpay payment ID: " + str(attempt.gateway_payment_id)),
        p("Payment method: " + (attempt.method or "Online")),
        Spacer(1, 12), p("Customer: " + order.shipping_address.get("full_name", "")),
        p(order.customer_email), Spacer(1, 12),
    ]
    rows = [["Product", "Qty", "Unit (INR)", "Total (INR)"]]
    for item in order.items.all():
        rows.append([p(item.product_name + (" – " + item.size_label if item.size_label else "")), str(item.quantity),
                    f"{item.unit_price:.2f}", f"{item.line_total:.2f}"])
    rows.extend([["Subtotal", "", "", f"{order.subtotal:.2f}"], ["Shipping", "", "", f"{order.shipping_amount:.2f}"],
                 ["Total paid (test)", "", "", f"{order.total:.2f}"]])
    table = Table(rows, colWidths=[240, 42, 95, 105], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#076807")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#076807")),
        ("LINEABOVE", (0, -1), (-1, -1), 1, colors.grey),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [table, Spacer(1, 15), p("Tax-inclusive demonstration pricing; no separate tax amount calculated.")]
    document.build(story)
    buffer.seek(0)
    return FileResponse(buffer, as_attachment=True, filename=f"Receipt-{order.order_number}.pdf", content_type="application/pdf")
