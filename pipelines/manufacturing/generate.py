"""Generate the raw extracts the manufacturing report would read from SAP via SQL Server.

  materials.csv       finished goods: category and batch size
  machines.csv        resources per stage and plant: shifts per weekday, standard output
  process_orders.csv  one row per process order (PRO): material, plant, batch, target
                      quantity, release date
  operations.csv      one row per PRO and stage: machine, start, end, actual and standard
                      hours, confirmed quantity
  goods_receipts.csv  receipts of finished goods into the warehouse, per PRO
  returns.csv         leftover components recorded for return from production to the
                      warehouse, and when (and by whom) the return document (IDN) was made

Every process order walks Mixing -> Filling -> Packing -> goods receipt, with waits between
stages; orders still in progress at AS_OF stop where they are. Everything is drawn from one
seeded random generator, so every run writes identical files.
"""

import datetime as dt
import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, SEED, START
from .reference import (
    MACHINES,
    PLANNERS,
    PLANTS,
    PRODUCT_CATEGORIES,
    STAGE_CODE,
    STAGE_RATE,
    STAGES,
    STORAGE_AREAS,
)

ORDERS_PER_MONTH = 160
MONTH_FACTOR = (0.95, 1.1, 1.15, 0.8, 1.0, 1.0, 1.05, 1.05, 1.1, 1.15, 1.1, 0.85)
# Waits between steps, in days: (low, high).
WAIT_BEFORE = {"Mixing": (0, 2), "Filling": (1, 4), "Packing": (0, 1)}  # Filling: bulk ageing
QC_RELEASE_DAYS = (1, 3)
HOLD_CHANCE = 0.06  # a batch put on hold (quality query, missing component) waits weeks


def at(day: dt.date, hours: float = 0) -> dt.datetime:
    return dt.datetime.combine(day, dt.time(6)) + dt.timedelta(hours=hours)


def generate_materials(rng: random.Random) -> list[dict]:
    materials = []
    for category, count in PRODUCT_CATEGORIES.items():
        for n in range(1, count + 1):
            materials.append(
                {
                    "material": f"FG{20001 + len(materials)}",
                    "material_name": f"{category} {n:02d}",
                    "category": category,
                    "batch_size": int(round(rng.uniform(2000, 8000), -2)),
                    # Latent, not exported: how well the recipe standard fits reality.
                    "_recipe_bias": rng.lognormvariate(0, 0.06),
                    "_volume": rng.lognormvariate(0, 0.5),
                }
            )
    return materials


def generate_machines(rng: random.Random) -> list[dict]:
    machines = []
    for stage, plants in MACHINES.items():
        number = 0
        for plant, shifts in plants.items():
            for shift_count in shifts:
                number += 1
                machines.append(
                    {
                        "machine": f"{STAGE_CODE[stage]}-{number:02d}",
                        "stage": stage,
                        "plant": plant,
                        "shifts": shift_count,
                        "std_output_per_hour": round(STAGE_RATE[stage] * rng.uniform(0.85, 1.15)),
                        "_efficiency": rng.lognormvariate(0, 0.08),
                    }
                )
    return machines


def month_starts():
    day = START
    while day <= AS_OF:
        yield day
        day = dt.date(day.year + day.month // 12, day.month % 12 + 1, 1)


def generate(raw_dir: Path) -> dict[str, int]:
    """Write the six raw extracts to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    materials = generate_materials(rng)
    machines = generate_machines(rng)
    pool = {
        (s, p): [m for m in machines if m["stage"] == s and m["plant"] == p]
        for s in STAGES
        for p in PLANTS
    }
    orders, operations, receipts, returns = [], [], [], []
    free = {m["machine"]: at(START) for m in machines}  # when each machine is next available

    for month in month_starts():
        month_end = dt.date(month.year + month.month // 12, month.month % 12 + 1, 1)
        month_end -= dt.timedelta(days=1)
        count = round(ORDERS_PER_MONTH * MONTH_FACTOR[month.month - 1])
        days = (month_end - month).days
        releases = sorted(month + dt.timedelta(days=rng.randint(0, days)) for _ in range(count))
        for release in releases:  # first released, first scheduled
            if release > AS_OF:
                continue
            material = rng.choices(materials, [m["_volume"] for m in materials])[0]
            plant = rng.choices(list(PLANTS), list(PLANTS.values()))[0]
            pro = f"{1000600000 + len(orders) + 1}"
            target = material["batch_size"]
            orders.append(
                {
                    "process_order": pro,
                    "batch": f"B{release:%y}{len(orders) + 1:05d}",
                    "material": material["material"],
                    "plant": plant,
                    "target_qty": target,
                    "release_date": release.isoformat(),
                }
            )
            clock = at(release)
            hold = rng.random() < HOLD_CHANCE
            finished = True
            for stage in STAGES:
                low, high = WAIT_BEFORE[stage]
                clock += dt.timedelta(days=rng.randint(low, high))
                if hold and stage == "Filling":
                    clock += dt.timedelta(days=rng.randint(7, 25))
                # Dispatch to the machine that can start soonest; it runs one order at a time.
                machine = min(
                    pool[stage, plant],
                    key=lambda m: (
                        max(clock, free[m["machine"]]) + dt.timedelta(hours=rng.uniform(0, 12))
                    ),
                )
                clock = max(clock, free[machine["machine"]])
                std_hours = target / machine["std_output_per_hour"]
                actual = std_hours * material["_recipe_bias"] * machine["_efficiency"]
                actual *= rng.lognormvariate(0, 0.07)
                end = clock + dt.timedelta(hours=actual * 24 / (8 * machine["shifts"]))
                free[machine["machine"]] = end
                started = clock.date() <= AS_OF  # if not, the order is queued for this machine
                confirmed = round(target * rng.uniform(0.96, 1.0)) if stage == "Packing" else target
                done = started and end.date() <= AS_OF
                operations.append(
                    {
                        "process_order": pro,
                        "stage": stage,
                        "machine": machine["machine"],
                        "start": clock.isoformat(timespec="minutes") if started else "",
                        "end": end.isoformat(timespec="minutes") if done else "",
                        "std_hours": round(std_hours, 2),
                        "actual_hours": round(actual, 2) if done else "",
                        "confirmed_qty": confirmed if done else "",
                    }
                )
                if not done:
                    finished = False
                    break
                clock = end
                packed = confirmed
            if not finished:
                continue
            gr_day = clock.date() + dt.timedelta(days=rng.randint(*QC_RELEASE_DAYS))
            if gr_day > AS_OF:
                continue
            # Large batches are often received in two parts.
            parts = (
                [packed]
                if packed < 5000 or rng.random() < 0.5
                else [packed // 2, packed - packed // 2]
            )
            for i, qty in enumerate(parts):
                day = gr_day + dt.timedelta(days=i * rng.randint(1, 2))
                receipts.append(
                    {"process_order": pro, "gr_date": min(day, AS_OF).isoformat(), "qty": qty}
                )
            returns.extend(return_lines(rng, pro, gr_day, len(returns)))

    write_csv(raw_dir / "materials.csv", strip(materials))
    write_csv(raw_dir / "machines.csv", strip(machines))
    write_csv(raw_dir / "process_orders.csv", orders)
    write_csv(raw_dir / "operations.csv", operations)
    write_csv(raw_dir / "goods_receipts.csv", receipts)
    write_csv(raw_dir / "returns.csv", returns)
    return {"process orders": len(orders), "operations": len(operations), "returns": len(returns)}


def return_lines(rng, pro: str, closed: dt.date, offset: int) -> list[dict]:
    """Leftover components of a finished order, recorded for return to the warehouse."""
    if rng.random() > 0.3:
        return []
    lines = []
    for _ in range(rng.choice((1, 1, 2))):
        area = rng.choice(list(STORAGE_AREAS))
        kind = "RM" if area == "PR10" else "PM"  # raw material at mixing, packaging later
        required = round(rng.uniform(50, 2000))
        withdrawn = round(required * (1 + rng.uniform(0.02, 0.18)))
        # Most return documents follow within days; some sit for months.
        delay = round(rng.lognormvariate(math.log(6), 1.1))
        created = closed + dt.timedelta(days=delay)
        created_ok = created <= AS_OF and rng.random() < 0.975
        lines.append(
            {
                "return_line": f"R{offset + len(lines) + 1:06d}",
                "process_order": pro,
                "component": f"{kind}-{rng.randint(1, 80):03d}",
                "component_type": "Raw material" if kind == "RM" else "Packaging material",
                "storage_area": area,
                "required_qty": required,
                "withdrawn_qty": withdrawn,
                "stock_type": "Quality inspection" if rng.random() < 0.12 else "Unrestricted",
                "recorded_date": closed.isoformat(),
                "idn_created_date": created.isoformat() if created_ok else "",
                "created_by": rng.choice(PLANNERS) if created_ok else "",
            }
        )
    return lines


def strip(records: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in records]
