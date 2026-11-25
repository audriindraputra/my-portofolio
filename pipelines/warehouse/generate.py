"""Generate the raw extracts the warehouse report would read from SAP via SQL Server.

  materials.csv      master data: type, category, unit price
  stock_monthly.csv  month-end stock, the month's consumption and next month's demand
  batches.csv        the batches in stock at AS_OF: receipt, retest and expiry dates,
                     stock type (unrestricted, quality inspection, blocked)
  activities.csv     warehouse tasks (transfer-order items) with their durations in work
                     hours, as the source system records them
  bins.csv           storage bins per area and whether they hold stock at AS_OF
  reservations.csv   material reservations for process orders: when raw material and
                     packaging were fully issued, or how far they got

Everything is drawn from one seeded random generator, so every run writes identical files.
"""

import datetime as dt
import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, SEED, START
from .reference import (
    ACTIVITY_TYPES,
    MATERIAL_TYPES,
    RETEST_MONTHS,
    SHELF_LIFE_MONTHS,
    STORAGE_AREAS,
)

ACTIVITY_START = dt.date(2025, 1, 1)
ACTIVITIES_PER_WEEKDAY = 150
RESERVATIONS_PER_WEEKDAY = 9
# Process improvements in 2026 make tasks and reservations faster.
YEAR_SPEED = {2025: 1.0, 2026: 0.82}


def add_months(day: dt.date, months: int) -> dt.date:
    year, month = divmod(day.month - 1 + months, 12)
    return dt.date(day.year + year, month + 1, min(day.day, 28))


def month_ends() -> list[dt.date]:
    ends, month = [], START
    while month <= AS_OF:
        ends.append(add_months(month, 1) - dt.timedelta(days=add_months(month, 1).day))
        month = add_months(month, 1)
    return ends


def days(start: dt.date, end: dt.date):
    day = start
    while day <= end:
        yield day
        day += dt.timedelta(days=1)


def add_workdays(day: dt.date, n: int) -> dt.date:
    while n > 0:
        day += dt.timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def generate_materials(rng: random.Random) -> list[dict]:
    materials = []
    for mtype, (code, categories, per_category, (lo, hi)) in MATERIAL_TYPES.items():
        for category in categories:
            for n in range(1, per_category + 1):
                life = rng.random()
                materials.append(
                    {
                        "material": f"{code[1:]}{len(materials) + 1:04d}",
                        "material_name": f"{category} {n:02d}",
                        "material_type": mtype,
                        "category": category,
                        "unit_price": round(math.exp(rng.uniform(math.log(lo), math.log(hi))), -2),
                        # Latent, not exported: demand and how the material's life ends.
                        "_demand": rng.lognormvariate(math.log(800), 0.9),
                        "_stops": (
                            rng.randint(2, 30) if life < 0.22 else None  # phased out
                        ),
                        "_overbuys": rng.random() < 0.12,  # buys far more than it needs
                    }
                )
    return materials


def generate_stock(rng: random.Random, materials: list[dict]) -> list[dict]:
    """Month-end stock: consumption draws stock down, replenishment refills it."""
    records = []
    ends = month_ends()
    for m in materials:
        stock = m["_demand"] * rng.uniform(2, 4)
        for i, end in enumerate(ends):
            active = m["_stops"] is None or i < m["_stops"]
            demand = m["_demand"] * rng.lognormvariate(0, 0.25) if active else 0
            consumed = min(stock, demand)
            stock -= consumed
            # Reorder below five weeks of demand; a late supplier can mean a stock-out.
            if active and stock < 1.2 * m["_demand"] and rng.random() > 0.15:
                cover = rng.uniform(8, 12) if m["_overbuys"] else rng.uniform(2.5, 4.5)
                stock += m["_demand"] * cover
            next_demand = m["_demand"] if (m["_stops"] is None or i + 1 < m["_stops"]) else 0
            records.append(
                {
                    "month_end": end.isoformat(),
                    "material": m["material"],
                    "consumed_qty": round(consumed),
                    "closing_qty": round(stock),
                    "demand_next_month": round(next_demand),
                }
            )
    return records


def generate_batches(rng: random.Random, materials: list[dict], stock: list[dict]) -> list[dict]:
    """Split each material's stock at AS_OF into batches, oldest smallest (FIFO)."""
    last = {r["material"]: r for r in stock if r["month_end"] == stock[-1]["month_end"]}
    batches = []
    for m in materials:
        qty = last[m["material"]]["closing_qty"]
        if qty <= 0:
            continue
        stopped = m["_stops"] is not None
        parts = rng.choice((1, 2, 2, 3, 4))
        weights = sorted(rng.random() + 0.2 for _ in range(parts))
        shares = [w / sum(weights) for w in weights]
        remaining = qty
        for i, share in enumerate(shares):
            part = remaining if i == parts - 1 else round(qty * share)
            remaining -= part
            if part <= 0:
                continue
            # A phased-out material's stock is as old as its last purchase.
            newest = 30 * (len(month_ends()) - m["_stops"]) if stopped else 0
            age = newest + rng.randint(0, 120) + (parts - 1 - i) * rng.randint(40, 120)
            received = AS_OF - dt.timedelta(days=age)
            low, high = SHELF_LIFE_MONTHS[m["material_type"]]
            expiry = add_months(received, rng.randint(low, high))
            retest = (
                add_months(received, RETEST_MONTHS * (1 + max(0, age - 330) // 365))
                if m["material_type"] == "Raw material"
                else None
            )
            roll = rng.random()
            stock_type = "Unrestricted"
            blocked_since = None
            if age < 10 and roll < 0.5:
                stock_type = "Quality inspection"
            elif roll < 0.07:
                stock_type = "Blocked"
                blocked_since = received + dt.timedelta(days=rng.randint(0, max(0, age - 1)))
            batches.append(
                {
                    "batch": f"{received:%y%m}{len(batches) + 1:05d}",
                    "material": m["material"],
                    "qty": part,
                    "received_date": received.isoformat(),
                    "retest_date": retest.isoformat() if retest else "",
                    "expiry_date": expiry.isoformat(),
                    "stock_type": stock_type,
                    "blocked_since": blocked_since.isoformat() if blocked_since else "",
                }
            )
    return batches


def work_hours(rng: random.Random, median: float, speed: float) -> float:
    return round(rng.lognormvariate(math.log(median * speed), 0.7), 2)


def generate_activities(rng: random.Random) -> list[dict]:
    names = list(ACTIVITY_TYPES)
    weights = [w for _, w in ACTIVITY_TYPES.values()]
    records = []
    for day in days(ACTIVITY_START, AS_OF):
        if day.weekday() == 6:
            continue
        speed = YEAR_SPEED[day.year]
        count = ACTIVITIES_PER_WEEKDAY if day.weekday() < 5 else ACTIVITIES_PER_WEEKDAY // 4
        for _ in range(round(count * rng.uniform(0.8, 1.2))):
            kind = rng.choices(names, weights)[0]
            group = ACTIVITY_TYPES[kind][0]
            age = (AS_OF - day).days
            confirmed = kind != "Cancel" and not (age < 3 and rng.random() < 0.4 / (age + 1))
            records.append(
                {
                    "activity_id": f"TO{len(records) + 1:07d}",
                    "activity_type": kind,
                    "created_date": day.isoformat(),
                    "status": "Closed" if confirmed or kind == "Cancel" else "Open",
                    "gr_to_create_hours": work_hours(rng, 1.5, speed)
                    if kind == "Goods Receipt"
                    else "",
                    "create_to_confirm_hours": work_hours(rng, 2.5, speed) if confirmed else "",
                    "confirm_to_gi_hours": work_hours(rng, 4.0, speed)
                    if confirmed and group == "Issuing"
                    else "",
                }
            )
    return records


def generate_bins(rng: random.Random) -> list[dict]:
    bins = []
    for area, (count, fullness) in STORAGE_AREAS.items():
        prefix = "".join(word[0] for word in area.split()).upper()
        for n in range(1, count + 1):
            bins.append(
                {
                    "bin": f"{prefix}-{(n - 1) // 20 + 1:02d}-{(n - 1) % 20 + 1:02d}",
                    "storage_area": area,
                    "occupied": int(rng.random() < fullness),
                }
            )
    return bins


def generate_reservations(rng: random.Random) -> list[dict]:
    records = []
    for day in days(ACTIVITY_START, AS_OF):
        if day.weekday() >= 5:
            continue
        for _ in range(round(RESERVATIONS_PER_WEEKDAY * rng.uniform(0.6, 1.4))):
            no_pro = rng.random() < 0.06  # manual reservations without a process order
            needs = {"rm": rng.random() < 0.85, "pm": rng.random() < 0.9}
            if not any(needs.values()):
                needs["pm"] = True
            record = {
                "reservation": f"{4000000 + len(records) + 1}",
                "process_order": "" if no_pro else f"{1000600000 + rng.randint(1, 6000)}",
                "created_date": day.isoformat(),
            }
            for part in ("rm", "pm"):
                issued, progress = "", ""
                if needs[part]:
                    wait = round(rng.lognormvariate(math.log(1.8 * YEAR_SPEED[day.year]), 0.75))
                    done = add_workdays(day, wait)
                    if done <= AS_OF:
                        issued, progress = done.isoformat(), "Complete"
                    else:
                        progress = "Partial" if rng.random() < 0.4 else "Not started"
                record[f"{part}_required"] = int(needs[part])
                record[f"{part}_issued_date"] = issued
                record[f"{part}_progress"] = progress
            records.append(record)
    return records


def generate(raw_dir: Path) -> dict[str, int]:
    """Write the six raw extracts to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    materials = generate_materials(rng)
    stock = generate_stock(rng, materials)
    tables = {
        "materials": [{k: v for k, v in m.items() if not k.startswith("_")} for m in materials],
        "stock_monthly": stock,
        "batches": generate_batches(rng, materials, stock),
        "activities": generate_activities(rng),
        "bins": generate_bins(rng),
        "reservations": generate_reservations(rng),
    }
    for name, records in tables.items():
        write_csv(raw_dir / f"{name}.csv", records)
    return {name: len(records) for name, records in tables.items()}
