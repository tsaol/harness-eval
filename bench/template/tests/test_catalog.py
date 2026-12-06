import pytest


def test_get_and_len(catalog):
    assert catalog.get("PEN").name == "Gel pen"
    assert len(catalog) == 4


def test_duplicate_rejected(catalog):
    with pytest.raises(ValueError):
        catalog.add("PEN", "Another pen", "2.00")


def test_by_category_sorted(catalog):
    assert [p.sku for p in catalog.by_category("office")] == ["LAMP", "PAD", "PEN"]
