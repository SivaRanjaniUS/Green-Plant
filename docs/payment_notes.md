# Green Plant — Razorpay test payments

This patch assumes the 76-test checkout and cancellation checkpoint. No live payment capability is enabled.

## Install

1. Install dependencies: `python -m pip install razorpay reportlab python-dotenv`
2. Place **only test keys** in the local ignored .env file. Never commit secrets. The optional webhook secret is a separate credential.
3. From the project root run `python docs/install_payments.py`, `python manage.py makemigrations orders`, `python manage.py migrate`.
4. Run `python manage.py test --settings=config.test_settings` (88 tests expected). Restart Django.
5. In Razorpay configure automatic capture for test payments if needed. The application will not treat an authorized payment as paid.

## Test locally

- Confirm checkout, press Pay Now, use an official Razorpay test card or simulated UPI details. Never enter real payment credentials.
- Successful captured payment should update order, consume reserved stock once, remove purchased cart quantities for cart checkout, preserve cart for Buy Now, and enable payment receipt PDF.
- Dismiss or fail checkout; no stock consumption. Check payment status before retrying the same provider order.
- In Django Admin, inspect Payment attempts, Orders, Stock reservations, and Inventory movements.
- PDF is a test payment receipt, not a tax invoice. It uses the order snapshot and gateway reference, not card details; default PDF font is intended for Latin-script text.

## Deployment and limits

- Keep `RAZORPAY_KEY_ID` (prefix `rzp_test_`) and `RAZORPAY_KEY_SECRET` as deployment secrets. Live prefixes rejected by the app.
- Optional webhook: configure a separate secret in deployment and sandbox Dashboard, event `payment.captured`, URL `https://YOUR-HOST/orders/razorpay/webhook/`. Server validates the raw-body signature and fetches the capture independently. Until webhook is configured, customer can use Check payment status to reconcile if browser callback was lost.
- A payment-started order is not automatically expired or cancelled, even when gateway creation is ambiguous. This intentionally avoids releasing inventory while a payment could settle. Unresolved attempts require staff to compare the local order with Razorpay dashboard and reconcile. Automated timeout recovery, refunds, and alerts are post-demo production tasks.
- Test integration uses real gateway sandbox APIs but does not transfer money; actual sandbox credentials, successful/failure requests, and webhook delivery must be verified by the developer.
- No separate tax amount is calculated.
