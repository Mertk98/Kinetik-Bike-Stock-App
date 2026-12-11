from __future__ import annotations

import csv
from pathlib import Path

from kinetik_stock.models import CSV_FIELDNAMES, StockItem


def write_csv(items: list[StockItem], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for item in items:
            writer.writerow(item.as_csv_row())


def write_shared_layout(rows: list[dict], output_path: Path) -> None:
    """Write per-brand report rows in the shared layout (same columns as
    the Transition Bikes output). Each row carries its shared-layout values
    under the "_shared" key."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row["_shared"].get(k, "") for k in CSV_FIELDNAMES})


def shared_row(brand, sku, title, size, color, price, availability, eta) -> dict:
    return {
        "brand": brand,
        "sku": sku,
        "product_title": title,
        "size": size or "",
        "color": color or "",
        "regular_retail": "" if price is None else price,
        "availability": availability,
        "eta_date": eta or "N/A",
    }
