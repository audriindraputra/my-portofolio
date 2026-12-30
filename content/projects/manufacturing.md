title: "Manufacturing: orders, machines and material returns"
kind: Dashboard
summary: "A thirteen-page Power BI report on a cosmetics factory, rebuilt for the web on synthetic data as three parts: process orders, machines and returns of leftover material to the warehouse."
stack: [SAP HANA, SSIS, SQL Server, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-07
dashboard: manufacturing
card_summary: "Tracks production orders, machine use and leftover materials sent back to the warehouse."
card_stack: [SAP HANA, SSIS, SSAS, Power BI]
glance:
  problem: "Production management needed to see late orders, busy machines and overdue returns in one report."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "Three dashboard parts on synthetic data: process orders, machines and material returns."

## The problem

A factory turns bulk into finished cosmetics in three stages: mixing, filling and packing.
Each batch is a process order (PRO) that ends with a goods receipt into the warehouse.
Production management needed one report for three groups of questions:

- **Process orders:** how much was produced against last year, how many orders arrive
  within the 14-day target, and which ones ran off their recipe standard?
- **Machines:** how busy is each mixer, filler and packing line, how fast does it run
  against its standard, and where are orders queueing right now?
- **Returns:** components withdrawn beyond what an order needed must go back to the
  warehouse. Which returns are still waiting for their document (IDN), and for how long?

The original is a thirteen-page Power BI report on a live connection to an SSAS model.
**All data shown here is synthetic**: plants, machines, products and planners are numbered
rather than named, and order and batch numbers only follow SAP conventions.

## Original vs. this rebuild

The web version keeps the layers of the original and swaps each one for a tool that runs
without a server:

| Layer | Original report | This page |
|---|---|---|
| Source | SAP production orders, confirmations, goods receipts and stock on SAP HANA | CSV extracts from a seeded Python script (synthetic) |
| Load | SSIS into SQL Server | DuckDB reads the CSVs |
| Model and measures | SSAS model with DAX measures | SQL staging tables and marts in DuckDB |
| Report | Power BI on a live connection to SSAS | JavaScript dashboard on GitHub Pages |
| Scope | Thirteen pages | Three parts |

The report's three groups (process orders, machines, returns) and its main measures come
from the original; its eight detail and monitoring pages became the tables inside each
part.

## How the web version is built

```
generate.py ──► raw CSV extracts ──► DuckDB ──► staging ──► marts ──► JSON ──► dashboard
(seeded)        orders, operations,           typed       orders, machine      (this page)
                receipts, returns             copies      months, returns
```

- **Generate:** a seeded Python script runs about 170 process orders a month through 24
  machines in two plants. Each order waits for and runs on one machine per stage, bulk
  ages between mixing and filling, a few batches go on hold, and orders still in progress
  at the cut-off date stop where they are. Finished orders sometimes leave components
  behind, recorded for return to the warehouse.
- **Transform:** SQL models build one row per process order (lead time, delivery status,
  recipe status, current step), one row per machine and month (hours run, shift hours,
  standard hours), and one row per return line (age, whether its IDN exists).
- **Serve:** year and plant slices are pre-computed with `GROUPING SETS`; the machine part
  receives monthly hours per machine, which the browser only sums and divides.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Definitions

- **Lead time:** release date to the last goods receipt. On time means 14 days or fewer.
- **Recipe status:** GOOD when an order's machine hours over all stages are within ±10% of
  the recipe standard.
- **Planned utilization:** hours run against the machine's shift hours (shifts × 8 hours
  on weekdays); **theoretical utilization** against every hour of the month.
- **Performance:** standard hours for the work done, per hour actually run.
- **Return waiting:** a line recorded for return whose IDN has not been created yet.

## Design decisions

- **Snapshots are labelled as snapshots.** Open orders, machine queues and returns waiting
  for an IDN describe today, so their charts say "today" and ignore the year filter.
- **Bars instead of pies.** Order status, results against the recipe and delivery by plant
  were pies in the original; here they are bars on a common scale, or tables.
- **One utilization at a time.** Planned and theoretical utilization answer different
  questions, so the chart shows planned and the tooltip and table add theoretical.
- **From totals to the orders behind them.** Each part ends with the list that explains it:
  orders to review, and returns that are still waiting.

## Data quality

The pipeline is covered by tests that run before every deploy: operations follow the stage
order and never end before they start, a finished order has all three stages done, every
order has exactly one delivery status, machine hours never exceed the hours in a month,
plant slices add up to the total, return quantities are positive, and the generator is
byte-for-byte reproducible.
