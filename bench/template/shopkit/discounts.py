"""Bulk tiers and coupons."""
from decimal import Decimal

from .money import percent, to_money

# (min_qty, percent_off), highest tier first
BULK_TIERS = [(50, 10), (10, 5)]

COUPONS = {
    "WELCOME5": {"kind": "fixed", "amount": "5.00", "min_subtotal": "20.00"},
    "SAVE10": {"kind": "percent", "amount": "10", "min_subtotal": "0"},
}


def bulk_percent(qty: int) -> int:
    for min_qty, pct in BULK_TIERS:
        if qty > min_qty:
            return pct
    return 0


def line_discount(line_total: Decimal, qty: int) -> Decimal:
    return percent(line_total, bulk_percent(qty))


def coupon_discount(code, subtotal: Decimal) -> Decimal:
    if not code:
        return Decimal("0")
    rule = COUPONS.get(code.upper())
    if rule is None:
        raise ValueError(f"unknown coupon {code}")
    if subtotal < to_money(rule["min_subtotal"]):
        return Decimal("0")
    if rule["kind"] == "fixed":
        return min(to_money(rule["amount"]), subtotal)
    return percent(subtotal, rule["amount"])
