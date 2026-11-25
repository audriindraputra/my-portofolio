"""Export the marts as one JSON document shaped for the dashboard.

Every filter combination the dashboard offers is pre-computed here, so the browser
only picks a slice and draws it; no measure is re-implemented in JavaScript.
"""

import json
from pathlib import Path

import duckdb

from ..common import rows, write_json
from . import AS_OF, PACKAGE_DIR
from .generate import CHANNELS, PLATFORMS, SEGMENTS
from .reference import ISLANDS, project

STATUSES = ("Tapped", "Untapped", "White space")


def coverage(registered: int, market: int) -> float:
    return round(registered / market, 4) if market else 0.0


def overview_slice(con, year: int, channel: str) -> dict:
    trend = rows(
        con,
        """select snapshot_date, is_year_end, outlets_in_market, registered_outlets
           from mart_coverage_trend where channel = ? and year in (?, ?) order by snapshot_date""",
        [channel, year - 1, year],
    )
    baseline = next(r for r in trend if r["snapshot_date"].year == year - 1 and r["is_year_end"])
    in_year = [r for r in trend if r["snapshot_date"].year == year]
    current = in_year[-1]

    revenue = rows(
        con,
        """select strftime(month_start, '%Y-%m') as month, channel, revenue
           from mart_revenue_trend where year = ? and (? = 'All' or channel = ?)
           order by month_start""",
        [year, channel, channel],
    )
    months = [r["snapshot_date"].strftime("%Y-%m") for r in in_year]
    revenue_trend = [
        {
            "month": month,
            "values": {r["channel"]: int(r["revenue"]) for r in revenue if r["month"] == month},
        }
        for month in months
    ]

    by_attribute = {}
    for attribute in ("channel", "segment", "platform"):
        # The channel breakdown always shows every channel; the page highlights the filter.
        channel_filter = "All" if attribute == "channel" else channel
        by_attribute[attribute] = [
            {
                "category": r["category"],
                "outlets_in_market": r["outlets_in_market"],
                "registered_outlets": r["registered_outlets"],
                "coverage": coverage(r["registered_outlets"], r["outlets_in_market"]),
            }
            for r in rows(
                con,
                """select category, outlets_in_market, registered_outlets
                   from mart_coverage_by_attribute
                   where year = ? and channel_filter = ? and attribute = ?""",
                [year, channel_filter, attribute],
            )
        ]

    cities = rows(
        con,
        """select c.city, c.province, c.island, m.outlets_in_market, m.registered_outlets
           from mart_coverage_by_city as m join stg_cities as c using (city_key)
           where m.year = ? and m.channel_filter = ?""",
        [year, channel],
    )
    for city in cities:
        city["coverage"] = coverage(city["registered_outlets"], city["outlets_in_market"])
        city["not_registered"] = city["outlets_in_market"] - city["registered_outlets"]
    cities.sort(key=lambda c: (-c["not_registered"], c["city"]))

    return {
        "snapshot": current["snapshot_date"].isoformat(),
        "baseline": baseline["snapshot_date"].isoformat(),
        "kpi": {
            "outlets_in_market": current["outlets_in_market"],
            "registered_outlets": current["registered_outlets"],
            "not_registered": current["outlets_in_market"] - current["registered_outlets"],
            "coverage": coverage(current["registered_outlets"], current["outlets_in_market"]),
            "baseline_coverage": coverage(
                baseline["registered_outlets"], baseline["outlets_in_market"]
            ),
        },
        "coverage_trend": [
            {
                "month": r["snapshot_date"].strftime("%Y-%m"),
                "coverage": coverage(r["registered_outlets"], r["outlets_in_market"]),
                "outlets_in_market": r["outlets_in_market"],
                "registered_outlets": r["registered_outlets"],
            }
            for r in in_year
        ],
        "revenue_trend": revenue_trend,
        "by_attribute": by_attribute,
        "cities": cities,
    }


def city_slice(con, year: int) -> list[dict]:
    cities = rows(
        con,
        """select city, province, island, latitude, longitude, outlets_in_market,
                  registered_outlets, transacting_outlets, revenue, status
           from mart_city_status where year = ? order by city""",
        [year],
    )
    for city in cities:
        city["x"], city["y"] = project(city.pop("longitude"), city.pop("latitude"))
        city["revenue"] = int(city["revenue"])
    return cities


def export(con: duckdb.DuckDBPyConnection, output: Path) -> dict:
    years = [
        r["year"]
        for r in rows(con, "select distinct year from dim_snapshot where year >= 2025 order by 1")
    ]
    document = {
        "meta": {
            "as_of": AS_OF.isoformat(),
            "years": years,
            "channels": list(CHANNELS),
            "segments": list(SEGMENTS),
            "platforms": list(PLATFORMS),
            "islands": list(ISLANDS),
            "statuses": list(STATUSES),
            "note": "Synthetic data generated by a seeded Python script. Outlet names and the "
            "company are fictional; cities and coordinates are real.",
        },
        "basemap": json.loads((PACKAGE_DIR / "basemap.json").read_text(encoding="utf-8")),
        "overview": {
            str(year): {ch: overview_slice(con, year, ch) for ch in ["All", *CHANNELS]}
            for year in years
        },
        "cities": {str(year): city_slice(con, year) for year in years},
    }
    write_json(document, output)
    return document
