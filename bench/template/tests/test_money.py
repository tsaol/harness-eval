from decimal import Decimal

import pytest
from shopkit.money import fmt, percent, round_money


def test_round_half_up():
    assert round_money(Decimal("0.125")) == Decimal("0.13")
    assert round_money(Decimal("2.675")) == Decimal("2.68")


def test_round_keeps_exact():
    assert round_money(Decimal("1.20")) == Decimal("1.20")


def test_percent():
    assert percent(Decimal("200"), 8) == Decimal("16")


def test_float_rejected():
    with pytest.raises(TypeError):
        round_money(0.1)


def test_fmt():
    assert fmt(Decimal("3")) == "3.00"
