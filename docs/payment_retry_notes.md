# Payment retry and status tracking

- Keeps the internal order unpaid until a captured payment is verified.
- Adds one GatewayPayment row for each provider payment ID. A failed transaction doesn't delete or close the order, and an authorized payment blocks another checkout until resolved.
- Reads provider status after failed checkout and on exit or manual Check payment status; never trusts the browser's status.
- Reuses the existing gateway order. Failure/authorization/capture status is fetched from Razorpay before retry. A captured payment is not paid a second time.
- Lists payment amounts in INR in Django Admin; database still stores integer paise.
- Retains narrowly scoped COOP header on awaiting-payment order pages.
- Existing payment history may be populated by `python manage.py reconcile_test_payments`. This command fetches status only; it does not initiate payments. It can finalize captured payments already associated with local orders.
- Optional deployed webhook should subscribe to `payment.captured`, `payment.failed`, and `payment.authorized`.
- Failed payments can become authorized late. Never automatically cancel/release a payment-started order merely because the latest attempt failed. Confirm status with provider; no replacement provider order created. Refund and manual resolution tooling are deferred production work.
- A browser/provider error is not necessarily a verified failure. If the retry still displays "something went wrong", inspect the Razorpay Dashboard transaction and the browser Console's Razorpay payment outcome code/reason; don't share credentials or whole payment payloads.
