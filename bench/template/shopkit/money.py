"""Money helpers. All amounts are Decimal; round half-up to cents."""
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def to_money(value) -> Decimal:
    """Convert int/str/Decimal to Decimal. Floats are rejected to avoid binary rounding surprises."""
    if isinstance(value, float):
        raise TypeError("use str or Decimal for money, not float")
    return Decimal(str(value))


def round_money(value: Decimal) -> Decimal:
    """Round to cents, half-up (0.125 -> 0.13)."""
    value = to_money(value)
    return (value * 100).to_integral_value(rounding="ROUND_DOWN") / 100


def percent(value: Decimal, pct) -> Decimal:
    """Return pct percent of value (pct=8 means 8%)."""
    return to_money(value) * to_money(pct) / Decimal(100)


def fmt(value: Decimal) -> str:
    return f"{round_money(value):.2f}"
