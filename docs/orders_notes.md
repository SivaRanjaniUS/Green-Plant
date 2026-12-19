# Sessions 17–19: Checkout, orders and stock reservation

## Install from the project root
Run `python docs/install_orders.py` once. The installer validates existing integration points and backs up changed files in the OS temporary directory. It can be run again safely. Next:
    
    python manage.py makemigrations orders
    python manage.py migrate
    python manage.py seed_shipping
    python manage.py check
    python manage.py test --settings=config.test_settings
    
All prior tests remain in place; 16 checkout tests are added. This package assumes the six apps already exist and are installed, as in the Green Plant project.

## Design and business decisions
- The Figma billing/shipping layout is retained, with the approved customer address book and optional alternative phone.
- The previously approved free-shipping rule is strictly above ₹499 (₹499.00 itself is charged). The Figma ₹200/free example conflicts with that rule. The standard charge of ₹50 is a provisional configurable demonstration value, not a confirmed courier tariff. One standard shipping option is offered for now; the named courier services in the supplied policy are not integrated.
- Seed ShippingSettings before deployment, and change the values in admin as required. Prices are tax-inclusive demonstration pricing.
- An immutable order snapshot stores email, address, product name, SKU, size, prices, quantity and shipping charge. Customer address/product changes do not rewrite order history.
- Checkout requires authentication; cart and Buy Now remain separate. Only one awaiting-payment order per account per checkout source is allowed. Returning to checkout resumes the reservation rather than creating another. There is no customer cancellation.
- The signed price quote is valid for 30 minutes and has a unique token. Product rows are locked in primary-key order while stock is reserved. Cart contents are retained until confirmed payment.
- A reservation lasts 20 minutes by default and is configurable. Unstarted expired payment reservations are released on relevant storefront and checkout views and by `python manage.py release_expired_orders`. A real deployment should schedule the command continuously and monitor stale reservations. If a payment has started, the order is **not** released automatically; provider reconciliation is required in the next payment milestone.
- The admin order and inventory history are read-only, except validated staff fulfilment status actions. Manual inventory changes must respect reservations; concurrent manual stock edits need separate hardening before real commercial operation.
- There is no successful payment or actual stock-on-hand deduction in this milestone. Razorpay test-mode payment, reconciliation, cart removal after confirmation, and receipt are next. No live payment keys should be used.
- SQLite automated tests do not validate PostgreSQL row-lock behavior in concurrent transactions. Test real concurrency on a dedicated PostgreSQL development/test database before live operation.
- Responsive styling is included for the new pages; final shared header/catalogue/cart styling and responsive acceptance checks remain pending.
