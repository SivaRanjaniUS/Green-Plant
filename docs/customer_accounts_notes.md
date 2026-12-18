# Sessions 13–14: My Profile and Saved Addresses

New functionality: authenticated profile editing, owner-scoped address CRUD, default selection, confirmation before removal, optional read-only staff inspection through Django Admin. Indian mobile and PIN format validation only; this is not postal address verification.

Installation: extract into the project root, then run `python docs/install_customer_accounts.py`. Review the four changed existing files with `git diff`. Run migrations for accounts, system check, and the tests with the existing test settings. The installer backs up existing files in the operating system's temporary folder. It does not replace the authentication implementation or homepage.

The Address class is imported by accounts/models.py, so Django includes it in the accounts app. The conditional unique constraint ensures at most one default address for each customer; the views use a transaction and lock the customer's row to coordinate concurrent changes in PostgreSQL. First address is the default, deleting the default promotes another. SQLite tests exercise behaviour but do not establish PostgreSQL concurrency guarantees. Orders will separately store an immutable address snapshot.

Profile forms deliberately exclude email, passwords, roles, and verification status. Staff need appropriate Django permissions to inspect addresses. Production access policies and real address verification remain client decisions.

Before deployment, test using two accounts and verify ownership protections. Never commit real customer details, .env, media, or private backups.
