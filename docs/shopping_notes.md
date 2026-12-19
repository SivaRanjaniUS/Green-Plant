# Sessions 15–16: Cart, wishlist and profile UX

Extract into the root after committing Sessions 13–14. Run:
- `python docs/install_shopping.py`
- `git diff`
- `python manage.py makemigrations shopping`
- `python manage.py migrate`
- `python manage.py check`
- `python manage.py test --settings=config.test_settings`

Guest cart and wishlist store only IDs/quantities in a Django session. Authenticated cart and wishlist persist in PostgreSQL. Login merges guest records under a unique token, with a transaction and per-customer row lock. Account shopping data is never copied into a newly logged-out guest session. Cart quantities are limited to available inventory; they do not reserve stock. Prices are recalculated from the product database. Buy Now keeps a separate session selection so the existing cart is not overwritten. Shipment selection, reservation, order and payment will follow in the next milestone. The checkout review is deliberately not an order/payment action.

All state-changing shopping operations use POST and CSRF protection. Redirects accept validated internal paths only. Customer profile has a separate read-only page and edit form; staff role label is visual only. City/state selection and final UI are deferred.

SQLite tests exercise logic, not concurrent PostgreSQL locking; production concurrency and payment integration still need verification. Session-based guest mutations are best-effort for multiple simultaneous tabs; a full production system may move guests to server-side carts with concurrency control.
