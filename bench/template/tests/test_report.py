from shopkit.report import parse_report, stock_report


def test_report_roundtrip(catalog, inventory):
    text = stock_report(inventory, catalog, ["PEN", "MUG"])
    rows = parse_report(text)
    assert rows == [{"sku": "MUG", "name": "Coffee mug", "available": 5},
                    {"sku": "PEN", "name": "Gel pen", "available": 200}]
