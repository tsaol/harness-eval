"""Price an order: lines -> bulk discount -> coupon -> shipping -> tax."""
from dataclasses import dataclass
from decimal import Decimal

from .discounts import coupon_discount, line_discount
from .money import percent, round_money, to_money

TAX_RATES = {"US-CA": "7.25", "US-OR": "0", "US-NY": "8.875"}
FREE_SHIPPING_FROM = Decimal("100.00")
FLAT_SHIPPING = Decimal("7.50")


@dataclass
class Quote:
    subtotal: Decimal
    discount: Decimal
    shipping: Decimal
    tax: Decimal
    total: Decimal


def price_order(order, catalog) -> Quote:
    subtotal = Decimal("0")
    discount = Decimal("0")
    for line in order.lines:
        product = catalog.get(line.sku)
        line_total = product.unit_price * line.qty
        subtotal += line_total
        discount += round_money(line_discount(line_total, line.qty))
    after_bulk = subtotal - discount
    discount += round_money(coupon_discount(order.coupon, after_bulk))
    discounted = subtotal - discount
    shipping = Decimal("0") if discounted >= FREE_SHIPPING_FROM or not order.lines else FLAT_SHIPPING
    rate = TAX_RATES.get(order.region)
    if rate is None:
        raise ValueError(f"no tax rate for {order.region}")
    tax = round_money(percent(discounted, to_money(rate)))
    total = discounted + shipping + tax
    return Quote(round_money(subtotal), round_money(discount), shipping, tax, round_money(total))
