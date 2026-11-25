"""Run every dashboard pipeline. Keys match the `dashboard` field of a case study."""

from .forecast.pipeline import run as run_forecast
from .internal_audit.pipeline import run as run_internal_audit
from .manufacturing.pipeline import run as run_manufacturing
from .market_coverage.pipeline import run as run_market_coverage
from .procurement.pipeline import run as run_procurement
from .warehouse.pipeline import run as run_warehouse

PIPELINES = {
    "market-coverage": run_market_coverage,
    "internal-audit": run_internal_audit,
    "procurement": run_procurement,
    "forecast": run_forecast,
    "manufacturing": run_manufacturing,
    "warehouse": run_warehouse,
}


def run_all() -> dict[str, dict[str, int]]:
    return {name: run() for name, run in PIPELINES.items()}
