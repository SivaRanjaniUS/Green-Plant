GREEN PLANT — Sessions 11 and 12

Extract this ZIP inside your existing Green-Plant project root, where manage.py
exists. Merge directories, do not delete your existing apps or authentication
files. Replacement files: core/context_processors.py, core/views.py,
catalog/views.py. Other Python modules, templates, static UI files and tests
are new. Do NOT replace the full project or overwrite your .env.

Update config/urls.py, keeping the existing admin, accounts and local media
configuration:

    path("shop/", include("catalog.urls")),
    path("", include("core.urls")),

Run from the activated virtual environment:

    python manage.py check
    python manage.py seed_storefront --assets ".\seed_assets\Images - Ayurvedic and herbal products booking websie.zip"
    python manage.py test --settings=config.test_settings
    python manage.py runserver

The command requires the prior seed_catalog.py management command and your
original ZIP / extracted assets folder. No new packages or migrations required.

Set the manually created Catullus Oil product's Is best seller check box if
you want it to appear alongside the two other Figma featured selections.
The command preserves existing banners/content; change them in Admin.

Open / for homepage; /shop/ for product list; /shop/search/?q=hair+care
for search. Header uses database brand settings; test category and shop menus.
Wishlist, cart and enquiry submission are intentionally NOT connected yet.
No unverified testimonials or certification marks are published. Information
pages contain draft demonstration copy and require business confirmation.
The Andika font is loaded from Google Fonts when network access is available.
Static icons and a neutral placeholder are bundled; uploaded media stays
in local media storage for development. The completed deployment will use
Cloudinary.

The exact visual match and mobile browser behavior will be reviewed in the
user's local environment. Run the included test cases to validate integration.
