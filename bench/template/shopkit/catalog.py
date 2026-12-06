"""Product catalog."""
from dataclasses import dataclass
from decimal import Decimal

from .money import to_money


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_price: Decimal
    category: str = "general"


class Catalog:
    def __init__(self):
        self._products = {}

    def add(self, sku, name, unit_price, category="general"):
        if sku in self._products:
            raise ValueError(f"duplicate sku {sku}")
        product = Product(sku, name, to_money(unit_price), category)
        self._products[sku] = product
        return product

    def get(self, sku) -> Product:
        try:
            return self._products[sku]
        except KeyError:
            raise KeyError(f"unknown sku {sku}") from None

    def by_category(self, category):
        return sorted((p for p in self._products.values() if p.category == category), key=lambda p: p.sku)

    def __len__(self):
        return len(self._products)
