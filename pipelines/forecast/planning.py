"""The production planners' forecast, as they build it in Excel.

For every run at month H, each material x channel gets a forecast for H+1 .. H+horizon:
the mean of its sales orders in the last `window` months up to and including H. A moving
average carries the last level forward, so it lags behind launches, promotions and
delistings; that lag is what the accuracy report measures.
"""

from collections.abc import Iterable


def add_months(month: str, n: int) -> str:
    year, mon = int(month[:4]), int(month[5:7]) - 1 + n
    return f"{year + mon // 12:04d}-{mon % 12 + 1:02d}"


def rolling_forecast(
    sales: dict[tuple[str, str, str], int], months: list[str], window: int, horizon: int
) -> Iterable[dict]:
    """sales maps (month, material, channel) -> quantity; months are 'YYYY-MM', in order."""
    keys = sorted({(material, channel) for _, material, channel in sales})
    for i in range(window - 1, len(months)):
        run = months[i]
        history = months[i - window + 1 : i + 1]
        for material, channel in keys:
            mean = sum(sales.get((m, material, channel), 0) for m in history) / window
            for step in range(1, horizon + 1):
                yield {
                    "forecast_month": run,
                    "requirement_month": add_months(run, step),
                    "material": material,
                    "channel": channel,
                    "rofo_qty": round(mean),
                }
