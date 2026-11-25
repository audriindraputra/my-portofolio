"""Generate the raw extracts the forecast report would read through SSIS into SQL Server.

  materials.csv     master data: finished-good material, category, ABC class
  sales_orders.csv  monthly sales-order quantity per material and channel (the actual)
  rofo.csv          the planners' rolling forecast from their Excel file (see planning.py)

Sales follow a level, a trend and seasonality (Lebaran, year-end online sales), plus the
events a moving average cannot see coming: launches, promotions and delistings. Everything
is drawn from one seeded random generator, so every run writes identical files.
"""

import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, HORIZON_MONTHS, MOVING_AVERAGE_MONTHS, SEED, START
from .planning import add_months, rolling_forecast
from .reference import ABC_CLASSES, CATEGORIES, CHANNELS, LEBARAN_MONTH


def month_list() -> list[str]:
    months, month = [], START.strftime("%Y-%m")
    while month <= AS_OF.strftime("%Y-%m"):
        months.append(month)
        month = add_months(month, 1)
    return months


def generate_materials(rng: random.Random, months: list[str]) -> list[dict]:
    materials = []
    for category, count in CATEGORIES.items():
        for n in range(1, count + 1):
            materials.append(
                {
                    "material": f"FG{10001 + len(materials)}",
                    "material_name": f"{category} {n:02d}",
                    "category": category,
                    "_volume": rng.lognormvariate(math.log(1800), 0.9),
                    "_growth": rng.uniform(-0.25, 0.35),  # per year
                    # A tenth of the range launches inside the period.
                    "_launch": rng.choice(months[6:-4]) if rng.random() < 0.1 else None,
                }
            )
    # ABC is declared by the planners, not computed: mostly by volume, with judgement.
    ranked = sorted(materials, key=lambda m: -m["_volume"])
    for i, m in enumerate(ranked):
        share = i / len(ranked)
        abc = "A" if share < 0.2 else "B" if share < 0.5 else "C"
        if rng.random() < 0.15:
            abc = rng.choice(ABC_CLASSES)
        m["abc_class"] = abc
    return materials


def seasonality(month: str, channel: str) -> float:
    year, mon = int(month[:4]), int(month[5:7])
    factor = 1.0
    if mon == LEBARAN_MONTH[year]:
        factor *= 1.35
    elif mon == LEBARAN_MONTH[year] - 1:
        factor *= 1.15
    elif mon == LEBARAN_MONTH[year] + 1:
        factor *= 0.8
    if channel == "E-commerce" and mon in (11, 12):
        factor *= 1.6 if mon == 11 else 1.3
    return factor


def generate_sales(rng: random.Random, materials: list[dict], months: list[str]) -> list[dict]:
    records = []
    for m in materials:
        for channel, share in CHANNELS.items():
            if rng.random() < 0.12:  # not every material is sold in every channel
                continue
            level = m["_volume"] * share * rng.lognormvariate(0, 0.3)
            # Some listings end inside the period: the forecast keeps expecting sales.
            delisted = rng.choice(months[8:]) if rng.random() < 0.06 else None
            for i, month in enumerate(months):
                if m["_launch"] and month < m["_launch"]:
                    continue
                if delisted and month >= delisted:
                    qty = 0
                else:
                    ramp = 1.0
                    if m["_launch"]:
                        age = months.index(month) - months.index(m["_launch"])
                        ramp = min(1.0, 0.25 + 0.25 * age)
                    trend = (1 + m["_growth"]) ** (i / 12)
                    promo = 1.8 if rng.random() < 0.05 else 1.0
                    noise = rng.lognormvariate(0, 0.22)
                    qty = round(level * ramp * trend * seasonality(month, channel) * promo * noise)
                records.append(
                    {"month": month, "material": m["material"], "channel": channel, "so_qty": qty}
                )
    return records


def generate(raw_dir: Path) -> dict[str, int]:
    """Write materials.csv, sales_orders.csv and rofo.csv to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    months = month_list()
    materials = generate_materials(rng, months)
    sales = generate_sales(rng, materials, months)
    by_key = {(r["month"], r["material"], r["channel"]): r["so_qty"] for r in sales}
    rofo = list(rolling_forecast(by_key, months, MOVING_AVERAGE_MONTHS, HORIZON_MONTHS))
    public = [{k: v for k, v in m.items() if not k.startswith("_")} for m in materials]
    write_csv(raw_dir / "materials.csv", public)
    write_csv(raw_dir / "sales_orders.csv", sales)
    write_csv(raw_dir / "rofo.csv", rofo)
    return {"materials": len(materials), "sales-order months": len(sales), "ROFO rows": len(rofo)}
