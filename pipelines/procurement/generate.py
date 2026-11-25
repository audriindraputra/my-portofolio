"""Generate the raw extracts the procurement report would read from SAP via SQL Server.

  suppliers.csv  master data: supplier and the material category it delivers
  po_lines.csv   one row per purchase-order item, with its goods receipts and quality
                 inspection rolled up the way the original fact table holds them:
                 received quantity, last goods-receipt date, inspected and rejected
                 quantity, and the usage-decision date

Everything is drawn from one seeded random generator, so every run writes identical files.
"""

import datetime as dt
import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, SEED, START
from .reference import CATEGORIES, SUPPLIERS_PER_CATEGORY

LINES_PER_MONTH = 210
# Purchasing peaks before the year-end season and dips around Lebaran.
MONTH_FACTOR = (0.9, 0.95, 1.0, 0.85, 1.0, 1.0, 1.05, 1.1, 1.15, 1.2, 1.1, 0.8)
# Supplier reviews start in 2025, so late and short deliveries fall year by year.
YEAR_FACTOR = {2024: 1.25, 2025: 1.0, 2026: 0.75}


def random_date(rng: random.Random, start: dt.date, end: dt.date) -> dt.date:
    return start + dt.timedelta(days=rng.randint(0, (end - start).days))


def month_starts(start: dt.date, end: dt.date):
    day = start
    while day <= end:
        yield day
        day = dt.date(day.year + day.month // 12, day.month % 12 + 1, 1)


def generate_suppliers(rng: random.Random) -> list[dict]:
    suppliers = []
    for category, count in SUPPLIERS_PER_CATEGORY.items():
        for _ in range(count):
            suppliers.append(
                {
                    "supplier_id": f"S{len(suppliers) + 1:03d}",
                    "supplier_name": f"Supplier {len(suppliers) + 1:02d}",
                    "category": category,
                    # Latent, not exported: how reliable the supplier is.
                    "_late": rng.uniform(0.04, 0.4),
                    "_short": rng.uniform(0.02, 0.22),
                    "_reject": rng.uniform(0.0, 0.05),
                    "_volume": rng.lognormvariate(0, 0.6),
                }
            )
    return suppliers


def generate_lines(rng: random.Random, suppliers: list[dict]) -> list[dict]:
    by_category = {c: [s for s in suppliers if s["category"] == c] for c in CATEGORIES}
    categories = list(CATEGORIES)
    shares = [CATEGORIES[c][1] for c in categories]
    lines, po_number = [], 4500010000
    for month in month_starts(START, AS_OF):
        month_end = dt.date(month.year + month.month // 12, month.month % 12 + 1, 1)
        month_end -= dt.timedelta(days=1)
        target = round(LINES_PER_MONTH * MONTH_FACTOR[month.month - 1] * rng.uniform(0.92, 1.08))
        count = 0
        while count < target:
            # One purchase order holds one to four items from the same supplier.
            category = rng.choices(categories, shares)[0]
            pool = by_category[category]
            supplier = rng.choices(pool, [s["_volume"] for s in pool])[0]
            _, _, lead_days, (qty_lo, qty_hi) = CATEGORIES[category]
            po_number += 1
            po_date = random_date(rng, month, min(month_end, AS_OF))
            for item in range(1, rng.choice((1, 1, 2, 2, 3, 4)) + 1):
                lines.append(order_line(rng, supplier, po_number, item, po_date, lead_days,
                                        qty_lo, qty_hi))  # fmt: skip
                count += 1
    return lines


def order_line(rng, supplier, po_number, item, po_date, lead_days, qty_lo, qty_hi) -> dict:
    factor = YEAR_FACTOR[po_date.year]
    delivery = po_date + dt.timedelta(days=lead_days + rng.randint(-3, 7))
    ordered = round(rng.uniform(qty_lo, qty_hi), -1)
    if rng.random() < supplier["_late"] * factor:
        arrival = delivery + dt.timedelta(days=round(rng.lognormvariate(math.log(5), 0.7)) + 1)
    else:
        arrival = delivery - dt.timedelta(days=rng.randint(0, 5))
    received = ordered
    if rng.random() < supplier["_short"] * factor:
        received = round(ordered * rng.uniform(0.4, 0.97), -1)

    record = {
        "po_document": str(po_number),
        "po_item": item * 10,  # SAP numbers PO items in steps of ten
        "supplier_id": supplier["supplier_id"],
        "po_date": po_date.isoformat(),
        "delivery_date": delivery.isoformat(),
        "ordered_qty": int(ordered),
        "received_qty": 0,
        "first_gr_date": "",
        "last_gr_date": "",
        "inspected_qty": 0,
        "rejected_qty": 0,
        "usage_decision_date": "",
    }
    if arrival > AS_OF:  # not delivered yet
        return record
    # A short delivery often arrives in two goods receipts.
    last_gr = arrival
    if received < ordered and rng.random() < 0.5:
        last_gr = arrival + dt.timedelta(days=rng.randint(3, 15))
    last_gr = min(last_gr, AS_OF)
    rejected = 0
    if rng.random() < 0.18:
        rejected = round(received * supplier["_reject"] * rng.lognormvariate(0, 0.8) * factor)
    decision = last_gr + dt.timedelta(days=rng.randint(1, 4))
    record |= {
        "received_qty": int(received),
        "first_gr_date": arrival.isoformat(),
        "last_gr_date": last_gr.isoformat(),
        "inspected_qty": int(received),
        "rejected_qty": min(int(rejected), int(received)),
        "usage_decision_date": decision.isoformat() if decision <= AS_OF else "",
    }
    return record


def generate(raw_dir: Path) -> dict[str, int]:
    """Write suppliers.csv and po_lines.csv to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    suppliers = generate_suppliers(rng)
    lines = generate_lines(rng, suppliers)
    public = [{k: v for k, v in s.items() if not k.startswith("_")} for s in suppliers]
    write_csv(raw_dir / "suppliers.csv", public)
    write_csv(raw_dir / "po_lines.csv", lines)
    return {"suppliers": len(suppliers), "PO lines": len(lines)}
