import pytest
from shopkit import OutOfStock


def test_reserve_and_commit(inventory):
    inventory.reserve("MUG", 3)
    assert inventory.available("MUG") == 2
    inventory.commit("MUG", 3)
    assert inventory.available("MUG") == 2


def test_out_of_stock(inventory):
    with pytest.raises(OutOfStock):
        inventory.reserve("MUG", 6)
