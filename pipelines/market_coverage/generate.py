"""Generate the synthetic raw extracts (CSV) the warehouse is built from.

Three files, shaped like the extracts behind the original report:
  cities.csv    reference: real cities/regencies, public coordinates
  outlets.csv   the outlet universe from market data; registered_date is set once an
                outlet becomes a customer (the "in market" flag in the original model)
  invoices.csv  sales invoices of registered outlets

Everything is driven by a seeded random generator, so the output is byte-identical
on every run.
"""

import datetime as dt
import math
import random
from pathlib import Path

from ..common import write_csv
from . import AS_OF, SEED, START
from .reference import CITIES

CHANNELS = {"Pharmacy": 0.5, "Beauty clinic": 0.3, "Beauty retail": 0.2}
SEGMENTS = {"Key account": 0.1, "Regular": 0.4, "Small": 0.5}
PLATFORMS = {"Offline": 0.6, "Omnichannel": 0.3, "Online": 0.1}

# tier -> (outlets in the market, share of them registered as customers)
TIERS = {
    "metro": (240, 0.62),
    "large": (150, 0.52),
    "mid": (85, 0.40),
    "small": (45, 0.28),
    "untapped": (35, 0.0),
    "late": (30, 0.30),
    "unmapped": (0, 0.0),
}

CHANNEL_FACTOR = {"Pharmacy": 1.0, "Beauty clinic": 1.15, "Beauty retail": 0.7}
SEGMENT_FACTOR = {"Key account": 1.5, "Regular": 1.0, "Small": 0.75}
PLATFORM_FACTOR = {"Offline": 1.0, "Omnichannel": 1.25, "Online": 0.55}
MONTHLY_ACTIVE = {"Key account": 0.92, "Regular": 0.72, "Small": 0.5}
INVOICES_PER_MONTH = {"Key account": (1, 4), "Regular": (1, 2), "Small": (1, 1)}
MEDIAN_INVOICE = {"Key account": 18_000_000, "Regular": 5_000_000, "Small": 1_500_000}
REVENUE_FACTOR = {"Pharmacy": 1.0, "Beauty clinic": 1.3, "Beauty retail": 0.8}
# Pre-Lebaran stock-up (March in both years) and a year-end bump.
SEASONALITY = {3: 1.25, 12: 1.15}

NAME_PREFIX = {"Pharmacy": "Apotek", "Beauty clinic": "Klinik", "Beauty retail": "Toko"}
NAME_WORDS = [
    "Sehat",
    "Sentosa",
    "Makmur",
    "Prima",
    "Medika",
    "Ayu",
    "Cantik",
    "Mulia",
    "Bunda",
    "Harapan",
    "Jaya",
    "Abadi",
    "Sejahtera",
    "Kasih",
    "Asih",
    "Sari",
    "Indah",
    "Murni",
    "Lestari",
    "Bahagia",
    "Cahaya",
    "Mentari",
    "Pelangi",
    "Melati",
]


def pick(rng: random.Random, weights: dict[str, float]) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def random_date(rng: random.Random, start: dt.date, end: dt.date) -> dt.date:
    return start + dt.timedelta(days=rng.randint(0, (end - start).days))


def month_starts(start: dt.date, end: dt.date):
    month = start.replace(day=1)
    while month <= end:
        yield month
        month = (month + dt.timedelta(days=32)).replace(day=1)


def generate_outlets(rng: random.Random) -> list[dict]:
    outlets = []
    for city_key, city in enumerate(CITIES, start=1):
        size, registered_share = TIERS[city.tier]
        count = round(size * rng.uniform(0.8, 1.2))
        for _ in range(count):
            channel, segment = pick(rng, CHANNELS), pick(rng, SEGMENTS)
            platform = pick(rng, PLATFORMS)
            if city.tier == "late":
                mapped = random_date(rng, dt.date(2026, 1, 1), dt.date(2026, 6, 30))
            elif rng.random() < 0.12:  # market data keeps growing during the window
                mapped = random_date(rng, START, AS_OF)
            else:
                mapped = random_date(rng, dt.date(2023, 1, 1), dt.date(2024, 12, 31))

            chance = (
                registered_share
                * CHANNEL_FACTOR[channel]
                * SEGMENT_FACTOR[segment]
                * PLATFORM_FACTOR[platform]
            )
            registered = None
            if rng.random() < min(chance, 0.95):
                # Most customers predate the window; the rest join steadily during it.
                if mapped < START and rng.random() < 0.6:
                    registered = random_date(rng, mapped, START - dt.timedelta(days=1))
                else:
                    registered = random_date(rng, max(mapped, START), AS_OF)

            outlets.append(
                {
                    "outlet_key": len(outlets) + 1,
                    "outlet_code": f"OUT-{len(outlets) + 1:05d}",
                    "outlet_name": f"{NAME_PREFIX[channel]} {' '.join(rng.sample(NAME_WORDS, 2))}",
                    "city_key": city_key,
                    "channel": channel,
                    "segment": segment,
                    "platform": platform,
                    "mapped_date": mapped.isoformat(),
                    "registered_date": registered.isoformat() if registered else "",
                }
            )
    return outlets


def generate_invoices(rng: random.Random, outlets: list[dict]) -> list[dict]:
    invoices = []
    for outlet in outlets:
        if not outlet["registered_date"]:
            continue
        registered = dt.date.fromisoformat(outlet["registered_date"])
        segment, channel = outlet["segment"], outlet["channel"]
        for index, month in enumerate(month_starts(max(registered, START), AS_OF)):
            if rng.random() > MONTHLY_ACTIVE[segment]:
                continue
            month_end = (month + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1)
            growth = 1 + 0.01 * index
            for _ in range(rng.randint(*INVOICES_PER_MONTH[segment])):
                median = MEDIAN_INVOICE[segment] * REVENUE_FACTOR[channel]
                amount = rng.lognormvariate(math.log(median), 0.5)
                amount *= SEASONALITY.get(month.month, 1.0) * growth
                day = random_date(rng, max(month, registered), min(month_end, AS_OF))
                invoices.append(
                    {
                        "invoice_no": f"INV-{month:%Y%m}-{len(invoices) + 1:06d}",
                        "invoice_date": day.isoformat(),
                        "outlet_key": outlet["outlet_key"],
                        "amount": round(amount, -3),
                    }
                )
    return invoices


def generate(raw_dir: Path) -> dict[str, int]:
    """Write cities.csv, outlets.csv and invoices.csv to raw_dir; return row counts."""
    rng = random.Random(SEED)
    raw_dir.mkdir(parents=True, exist_ok=True)
    cities = [
        {
            "city_key": key,
            "city": c.name,
            "province": c.province,
            "island": c.island,
            "latitude": c.lat,
            "longitude": c.lon,
        }
        for key, c in enumerate(CITIES, start=1)
    ]
    outlets = generate_outlets(rng)
    invoices = generate_invoices(rng, outlets)
    for name, rows in (("cities", cities), ("outlets", outlets), ("invoices", invoices)):
        write_csv(raw_dir / f"{name}.csv", rows)
    return {"cities": len(cities), "outlets": len(outlets), "invoices": len(invoices)}
