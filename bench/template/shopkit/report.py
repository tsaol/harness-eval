"""Back-office CSV export. Not used by pricing."""
import csv
import io


def stock_report(inventory, catalog, skus):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["sku", "name", "available"])
    for sku in sorted(skus):
        w.writerow([sku, catalog.get(sku).name, inventory.available(sku)])
    return buf.getvalue()


def parse_report(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    for row in rows:
        row["available"] = int(row["available"])
    return rows
