"""Orders and order lines."""
from dataclasses import dataclass


@dataclass
class OrderLine:
    sku: str
    qty: int

    def __post_init__(self):
        if self.qty <= 0:
            raise ValueError("qty must be positive")


class Order:
    def __init__(self, order_id, region="US-CA", coupon=None, lines=[]):
        self.order_id = order_id
        self.region = region
        self.coupon = coupon
        self.lines = lines

    def add(self, sku, qty):
        for line in self.lines:
            if line.sku == sku:
                line.qty += qty
                return line
        line = OrderLine(sku, qty)
        self.lines.append(line)
        return line

    def total_units(self):
        return sum(line.qty for line in self.lines)
