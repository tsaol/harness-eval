"""Stock levels and reservations."""


class OutOfStock(Exception):
    pass


class Inventory:
    def __init__(self):
        self._stock = {}
        self._reserved = {}

    def receive(self, sku, qty):
        if qty <= 0:
            raise ValueError("qty must be positive")
        self._stock[sku] = self._stock.get(sku, 0) + qty

    def available(self, sku):
        return self._stock.get(sku, 0) - self._reserved.get(sku, 0)

    def reserve(self, sku, qty):
        if qty > self.available(sku):
            raise OutOfStock(f"{sku}: want {qty}, have {self.available(sku)}")
        self._reserved[sku] = self._reserved.get(sku, 0) + qty

    def release(self, sku, qty):
        held = self._reserved.get(sku, 0)
        if qty > held:
            raise ValueError("cannot release more than reserved")
        self._reserved[sku] = held - qty

    def commit(self, sku, qty):
        """Ship reserved units: they leave both stock and reservations."""
        self.release(sku, qty)
        self._stock[sku] -= qty
