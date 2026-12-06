from shopkit import Order


def test_add_merges_same_sku():
    o = Order("A1")
    o.add("PEN", 2)
    o.add("PEN", 3)
    assert [(l.sku, l.qty) for l in o.lines] == [("PEN", 5)]


def test_orders_do_not_share_lines():
    a = Order("A2")
    a.add("MUG", 1)
    b = Order("A3")
    assert b.lines == []
    assert b.total_units() == 0
