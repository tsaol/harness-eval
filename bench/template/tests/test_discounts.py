from decimal import Decimal

from shopkit.discounts import bulk_percent, coupon_discount


def test_no_bulk_below_ten():
    assert bulk_percent(9) == 0


def test_bulk_tier_starts_at_ten():
    assert bulk_percent(10) == 5


def test_bulk_tier_fifty():
    assert bulk_percent(50) == 10
    assert bulk_percent(120) == 10


def test_coupon_fixed_needs_minimum():
    assert coupon_discount("WELCOME5", Decimal("19.99")) == 0
    assert coupon_discount("welcome5", Decimal("20.00")) == Decimal("5.00")


def test_coupon_percent():
    assert coupon_discount("SAVE10", Decimal("80")) == Decimal("8")
