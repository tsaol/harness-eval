from decimal import Decimal

from shopkit import Order, price_order


def test_small_order_pays_shipping(catalog):
    o = Order("P1", region="US-OR")
    o.add("PAD", 2)
    q = price_order(o, catalog)
    assert (q.subtotal, q.discount, q.shipping, q.tax, q.total) == (
        Decimal("6.20"), Decimal("0.00"), Decimal("7.50"), Decimal("0.00"), Decimal("13.70"))


def test_bulk_ten_pens(catalog):
    o = Order("P2", region="US-OR")
    o.add("PEN", 10)
    q = price_order(o, catalog)
    assert q.discount == Decimal("0.63")   # 5% of 12.50 = 0.625 -> 0.63
    assert q.total == Decimal("19.37")     # 12.50 - 0.63 + 7.50


def test_tax_rounding_ny(catalog):
    o = Order("P3", region="US-NY")
    o.add("MUG", 1)
    q = price_order(o, catalog)
    assert q.tax == Decimal("0.80")        # 8.875% of 8.99 = 0.7978... -> 0.80
    assert q.total == Decimal("17.29")


def test_free_shipping_with_coupon(catalog):
    o = Order("P4", region="US-CA", coupon="SAVE10")
    o.add("LAMP", 3)
    q = price_order(o, catalog)
    assert q.discount == Decimal("13.50")
    assert q.shipping == Decimal("0")
    assert q.tax == Decimal("8.81")        # 7.25% of 121.50 = 8.80875 -> 8.81
    assert q.total == Decimal("130.31")
