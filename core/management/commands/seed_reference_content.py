"""Restore the supplied Figma copy on the explicitly selected database."""
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import BusinessHighlight, ContentPage, SiteSettings


DEMO = (
    "TRAINING PROTOTYPE — The following is the wording supplied in the design reference. "
    "It is not a verified business statement or a binding commercial policy. "
    "This website uses demonstration payments only. Do not send money, merchandise or personal information "
    "to any contact mentioned in this reference."
)

PAGES = {
    "about-us": ("About Us", """Vanakkam!

When you search for herbal products, either they are too costly or are not completely chemical-free. For women like me, DIYs are the best option.

With the knowledge of herbs that I got from my grandmother, I used to prepare bath powders & hair packs for my personal use. But finding these herbs and getting the perfect blend is the hardest part for everyone.

Thus, we came up with Green Plant in 2017 will be everyone’s ‘grandma’. And here we are! We don’t have any secrets I would say. These are all our lost recipes. Get our ingredients list from the website, and grind your powders. Anyone can make it, the only thing is – you need to get them all FRESH. That keeps them as effective as The Pure Herbal Factory.

– Vijaya Mahadevan, Founder

Own Farm Cultivation

We take pride in cultivating the finest ingredients and herbs directly from our own farm. Our commitment to quality begins at the roots, ensuring that every product we offer is nurtured with care and harvested at its peak. By growing our ingredients sustainably and responsibly, we can guarantee the purity and potency of our herbal products. This hands-on approach allows us to maintain full control over the entire process, from seed to shelf, delivering natural, effective, and trustworthy solutions for your hair and skin care needs. Experience the difference with Tech Vaseegrah, where nature and science harmoniously come together."""),
    "shipping-policy": ("Shipping Policy", """Please carefully review our Shipping & Delivery Policy when purchasing our products. This policy will apply to any order you place with us.

WHAT ARE MY SHIPPING & DELIVERY OPTIONS?

We offer various shipping options. In some cases a third-party supplier may be managing our inventory and will be responsible for shipping your products.

Shipping Options

We offer shipping at the following rates:

INDIA POST 7-8 days
ST COURIER (within TAMIL NADU) 2 days
DTDC 3-4 days
TRACKON 5-7 days
Delivery 4-5 days

All times and dates given for delivery of the products are given in good faith but are estimates only.

DO YOU DELIVER INTERNATIONALLY?

We do not offer international shipping.

QUESTIONS ABOUT RETURNS?

If you have questions about returns, please review our Return Policy: https://greenplant.com/refund_returns/.

HOW CAN YOU CONTACT US ABOUT THIS POLICY?

If you have any further questions or comments, you may contact us by: Email: admin@vaseegrahveda.com"""),
    "privacy-policy": ("Privacy Policy", """Orders

When visitors places order on the site we collect the data shown in the checkout form, and also the visitor’s IP address and browser user agent string to help spam detection.

We use Google Analytics and Facebook Pixel for advertising purposes. We have no control over the data collected through this services.

Media

Any image or video you send with us will be utilized for marketing, and we’ll keep a copy of it in our records. You can ask us to delete your photo from any of our published materials if you like. Upon your request, we will remove them within 48 hours. Our contact page can be used to get in touch with us.

Cookies

If you places an order on our site you may opt-in to saving your name, email address and website in cookies. These are for your convenience so that you do not have to fill in your details again when you leave another comment. These cookies will last for one year.

If you visit our login page, we will set a temporary cookie to determine if your browser accepts cookies. This cookie contains no personal data and is discarded when you close your browser.

When you log in, we will also set up several cookies to save your login information and your screen display choices. Login cookies last for two days, and screen options cookies last for a year. If you select “Remember Me”, your login will persist for two weeks. If you log out of your account, the login cookies will be removed.

Embedded content from other websites

Articles on this site may include embedded content (e.g. videos, images, articles, etc.). Embedded content from other websites behaves in the exact same way as if the visitor has visited the other website.

These websites may collect data about you, use cookies, embed additional third-party tracking, and monitor your interaction with that embedded content, including tracking your interaction with the embedded content if you have an account and are logged in to that website.

Who we share your data with

If you request a password reset, your IP address will be included in the reset email.

How long we retain your data

If you leave a comment, the comment and its metadata are retained indefinitely. This is so we can recognize and approve any follow-up comments automatically instead of holding them in a moderation queue.

For users that register on our website (if any), we also store the personal information they provide in their user profile. All users can see, edit, or delete their personal information at any time (except they cannot change their username). Website administrators can also see and edit that information.

What rights you have over your data

If you have an account on this site, or have left comments, you can request to receive an exported file of the personal data we hold about you, including any data you have provided to us. You can also request that we erase any personal data we hold about you. This does not include any data we are obliged to keep for administrative, legal, or security purposes.

Where we send your data

Visitor comments may be checked through an automated spam detection service."""),
    "return-refund": ("Return & Refund", """Overview

Our refund and returns policy lasts 30 days. If 30 days have passed since your purchase, we can’t offer you a full refund or exchange.

To be eligible for a return, your item must be unused and in the same condition that you received it. It must also be in the original packaging.

Several types of goods are exempt from being returned. Goods such as Wooden accessories cannot be returned.

Additional non-returnable items:

DIY Powders, Edible Oils are not eligible for return.

To complete your return, we require a receipt or proof of purchase.

Our courier agent will be sent to your location for pickup of the article.

Any item not in its original condition, is damaged or missing parts for reasons not due to our error.

Any item that is requested for returned more than 30 days after delivery, will not be accepted.

Refunds

Once your return is received and inspected, we will send you an email to notify you that we have received your returned item.

We will also notify you of the approval or rejection of your refund.

If you are approved, then your refund will be processed, and a credit will automatically be applied to your credit card or original method of payment, within a certain amount of days.

Late or missing refunds

If you haven’t received a refund yet, first check your bank account again.

Then contact your credit card company, it may take some time before your refund is officially posted.

Next contact your bank. There is often some processing time before a refund is posted.

If you’ve done all of this and you still have not received your refund yet, please contact us at orders@vaseegrahveda.com.

Sale items

Only regular priced items may be refunded. Sale items cannot be refunded.

Exchanges

We only replace items if they are defective or damaged. If you need to exchange it for the same item, send us an email at orders@vaseegrahveda.com and send your item to: VASEEGRAH VEDA, No 9: VIJAYA NAGAR, SRINIVASAPURAM POST, THANJAVUR, TAMIL NADU-613009.

Gifts

If the item was marked as a gift when purchased and shipped directly to you, you’ll receive a gift credit for the value of your return. Once the returned item is received, a gift certificate will be mailed to you.

If the item wasn’t marked as a gift when purchased, or the gift giver had the order shipped to themselves to give to you later, we will send a refund to the gift giver and they will find out about your return.

Shipping returns

To return your product, you should mail your product to our address.

You will be responsible for paying for your own shipping costs for returning your item. Shipping costs are non-refundable. If you receive a refund, the cost of return shipping will be deducted from your refund.

Depending on where you live, the time it may take for your exchanged product to reach you may vary.

If you are returning more expensive items, you may consider using a trackable shipping service or purchasing shipping insurance. We don’t guarantee that we will receive your returned item.

Need help?

Contact us at orders@vaseegrahveda.com for questions related to refunds and returns."""),
}


class Command(BaseCommand):
    help = "Restore reference pages and footer on the selected database; preserves media and stock."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Confirm intentional replacement of demo page copy and footer contacts.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["apply"]:
            self.stdout.write("Dry run: four information pages, footer contact fields, and Handmade highlight would be updated. Re-run with --apply.")
            return
        for slug, (title, body) in PAGES.items():
            notice = DEMO
            if slug == "privacy-policy":
                notice += " The original analytics, cookies and comment descriptions below are mock-up copy, not a description of the implemented data processing."
            ContentPage.objects.update_or_create(
                slug=slug, defaults={"title": title, "body": notice + "\n\n" + body, "is_published": True}
            )
            self.stdout.write(f"Updated {title}")
        site, _ = SiteSettings.objects.get_or_create(pk=1)
        site.phone = "+91 345 24 567 76"
        site.contact_email = "greenplantherbal@gmail.com"
        site.website_display = "www.greenplant.com"
        site.address = "No.43, Sangar Nagar, Tirunelveli-627756"
        site.save(update_fields=["phone", "contact_email", "website_display", "address", "updated_at"])
        # Preserve supplied image and position; only correct this reference highlight.
        count = BusinessHighlight.objects.filter(title__iexact="Product Range").update(
            title="Handmade",
            description="Made with passion by a 12-member homemakers team. (Reference claim)",
        )
        self.stdout.write(self.style.SUCCESS(f"Reference copy restored; {count} Handmade highlight updated."))
