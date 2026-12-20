"""Turn the editable plain-text reference pages into semantic, escaped sections."""
from django import template
from core.models import BusinessHighlight, Certification

register = template.Library()

HEADINGS = {
    "Vanakkam!", "Own Farm Cultivation", "Orders", "Media", "Cookies",
    "Embedded content from other websites", "Who we share your data with",
    "How long we retain your data", "What rights you have over your data",
    "Where we send your data", "WHAT ARE MY SHIPPING & DELIVERY OPTIONS?",
    "Shipping Options", "We offer shipping at the following rates:",
    "DO YOU DELIVER INTERNATIONALLY?", "QUESTIONS ABOUT RETURNS?",
    "HOW CAN YOU CONTACT US ABOUT THIS POLICY?", "Overview",
    "Additional non-returnable items:", "Refunds", "Late or missing refunds",
    "Sale items", "Exchanges", "Gifts", "Shipping returns", "Need help?",
}


@register.filter
def reference_blocks(body):
    parts = [part.strip() for part in (body or "").replace("\r\n", "\n").split("\n\n") if part.strip()]
    notice = parts.pop(0) if parts and parts[0].startswith("TRAINING PROTOTYPE") else ""
    sections = []
    for part in parts:
        if part in HEADINGS:
            sections.append({"heading": part, "paragraphs": []})
        else:
            if not sections:
                sections.append({"heading": "", "paragraphs": []})
            sections[-1]["paragraphs"].append(part)
    return {"notice": notice, "sections": sections}


@register.simple_tag
def about_reference_extras():
    return {
        "highlights": BusinessHighlight.objects.filter(is_active=True),
        "certifications": Certification.objects.filter(is_active=True),
    }
