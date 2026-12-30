title: Production forecast accuracy
kind: Dashboard
summary: A Power BI report that scores the production-planning forecast against sales orders, rebuilt for the web with the planners' 3-month moving average reproduced on synthetic data.
stack: [Excel, SSIS, SQL Server, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-06
dashboard: forecast
card_summary: "Shows how close the production forecast lands to real sales orders, and which products miss most."
card_stack: [SSIS, SQL Server, SSAS, Power BI]
glance:
  problem: "A forecast that runs high piles up stock, and one that runs low sells out, so planners needed to see where it misses."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "Accuracy, biggest misses and forecast stability on synthetic data, with the planners' moving average reproduced."

## The problem

Production planning forecasts next month's demand for every finished good, and that
forecast (the rolling forecast, ROFO) drives what the factory makes and what purchasing
buys. When it runs high, stock piles up; when it runs low, products sell out. The team
needed to know:

- **Accuracy:** for what share of materials does the forecast land close to actual sales
  orders, within ±20% or the looser ±30%?
- **Misses:** which materials run furthest over or under, and does it differ by channel
  or by ABC class?
- **Stability:** how much does the forecast for a month change from one planning run to
  the next?

The original is a nine-page Power BI report. **All data shown here is synthetic**:
products are named by category and number only, and the channels are generic.

## Original vs. this rebuild

The web version keeps the steps of the original and swaps each one for a tool that runs
without a server:

| Step | Original | This page |
|---|---|---|
| Forecast | Planners compute a 3-month moving average | `planning.py` computes the same moving average |
| Hand-off | Results kept in Excel | CSV extract |
| Load | SSIS loads the Excel results into SQL Server | DuckDB reads the CSV |
| Actuals | Sales orders and deliveries in SQL Server | Sales orders from a seeded Python script (synthetic) |
| Scoring | Stored procedures build the fact and dimension tables | SQL staging tables and marts in DuckDB |
| Model and report | SSAS model with DAX measures, Power BI on a live connection | JavaScript dashboard on GitHub Pages |

The scoring rules come from the original: accuracy is forecast divided by sales orders,
and a material is accurate within ±20% (or ±30%), over the band "Over ROFO" and under it
"Under ROFO". The forecast-stability view follows the original's comparison with last
month's forecast.

## How the web version is built

```
generate.py ──► sales orders ──► planning.py ──► ROFO ──► DuckDB ──► marts ──► JSON ──► dashboard
(seeded)        material x        3-month         next 3             status,             (this page)
                channel x month   moving avg      months             misses, revisions
```

- **Generate:** a seeded Python script produces 100 finished goods in eight beauty
  categories, sold through five channels over three years. Sales follow a level, a trend
  and seasonality (Lebaran, and November and December peaks online), plus the events a
  moving average cannot foresee: launches, promotions and delistings.
- **Forecast:** every month, each material and channel gets a forecast for the next three
  months: the mean of its last three months of sales orders, exactly the planners' rule.
  The forecast for month H+1 uses sales up to month H.
- **Transform:** SQL models score each month with the forecast made the month before,
  at material and channel level and for the material as a whole, under both tolerances.
- **Serve:** every year, tolerance, channel and ABC class combination is pre-computed with
  `GROUPING SETS`, so the browser only selects a slice and draws it.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Design decisions

- **No sales means over-forecast.** A month with a forecast but no sales orders is scored
  "Over ROFO", and a month with neither is left out, so neither case is counted as an
  under-forecast.
- **Tolerance as a filter.** The original drew every chart twice, once for ±20% and once
  for ±30%. Here the tolerance is one control, and the chart shows one answer at a time.
- **Channel as a filter.** "All channels" scores each material as a whole; a channel scores
  that channel's share of it. The same page answers both questions.
- **Shares, not pies.** Status by month and by ABC class are stacked bars on one scale, so
  months and classes can be compared directly.
- **Consistent labels.** Accurate, Over ROFO and Under ROFO are spelled the same in every
  chart, legend and table.
- **Like-for-like comparisons.** A year in progress is compared with the same months of the
  previous year.

## Data quality

The pipeline is covered by tests that run before every deploy: every forecast is exactly
the 3-month moving average of the sales before it, no forecast uses sales from the month it
predicts, every scored month has exactly one status, channel views add up to the material
as a whole, status shares add up to 100%, and the generator is byte-for-byte reproducible.
