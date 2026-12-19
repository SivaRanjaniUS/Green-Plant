from django import template

register = template.Library()


@register.simple_tag
def cart_quantity(quantities, product_id):
    return (quantities or {}).get(product_id, 0)
