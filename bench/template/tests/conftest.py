import pytest
from shopkit import Catalog, Inventory


@pytest.fixture
def catalog():
    c = Catalog()
    c.add("PEN", "Gel pen", "1.25", "office")
    c.add("PAD", "Notepad", "3.10", "office")
    c.add("MUG", "Coffee mug", "8.99", "kitchen")
    c.add("LAMP", "Desk lamp", "45.00", "office")
    return c


@pytest.fixture
def inventory():
    inv = Inventory()
    inv.receive("PEN", 200)
    inv.receive("MUG", 5)
    return inv
