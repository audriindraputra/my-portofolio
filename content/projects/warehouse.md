title: "Warehouse: stock, batches, operations and reservations"
kind: Dashboard
summary: A fourteen-page Power BI report on a cosmetics warehouse, rebuilt for the web on synthetic data as four parts, from stock that no longer moves to materials reserved for production.
stack: [SAP HANA, SSIS, SQL Server, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-10
dashboard: warehouse
featured: 2
card_summary: "Shows which stock no longer moves, which batches expire soon, and whether production gets its materials on time."
card_stack: [SAP HANA, SSIS, SSAS, Power BI]
glance:
  problem: "The warehouse team needed one view of ageing stock, expiring batches, daily tasks and materials owed to production."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "Four dashboard parts on synthetic data, from inventory health to on-time production reservations."
preview_alt: "Dashboard with stock value by month, split into fast, slow and dead stock."

## The problem

A warehouse feeding a cosmetics factory holds raw materials, packaging and finished goods,
much of it in batches with a retest or expiry date. The warehouse team needed one report
for five groups of questions:

- **Inventory:** what is the stock worth, and how much of it no longer moves?
- **Batches:** which batches expire or need a retest soon, how old is the stock, and how
  long has blocked stock been held back?
- **Activity:** how many warehouse tasks run each month, and how long does a transfer order
  take to confirm and issue?
- **Bins:** how full is each storage area?
- **Production reservations:** is the material reserved for each process order issued to
  production on time?

The original is a fourteen-page Power BI report on a live connection to an SSAS model.
**All data shown here is synthetic**: materials are named by category and number, and the
storage areas are generic.

## Original vs. this rebuild

The web version keeps the layers of the original and swaps each one for a tool that runs
without a server:

| Layer | Original report | This page |
|---|---|---|
| Source | SAP inventory, batch, warehouse-task, bin and reservation data on SAP HANA | CSV extracts from a seeded Python script (synthetic) |
| Load | SSIS into SQL Server | DuckDB reads the CSVs |
| Model and measures | SSAS model with DAX measures | SQL staging tables and marts in DuckDB |
| Report | Power BI on a live connection to SSAS | JavaScript dashboard on GitHub Pages |
| Scope | Fourteen pages in five groups | Four parts covering all five groups |

Every group of the original is here. Activity and bins share one part, since both describe
day-to-day operations. Pages that repeated one chart four times (by quantity, value, batches
and materials) became one chart with a measure filter.

## How the web version is built

```
generate.py ──► raw CSV extracts ──► DuckDB ──► staging ──► marts ──► JSON ──► dashboard
(seeded)        stock, batches, tasks,        typed       movement, batches,  (this page)
                bins, reservations            copies      tasks, SLA
```

- **Generate:** a seeded Python script runs 142 materials month by month: consumption draws
  stock down, reorders refill it, a late supplier sometimes empties it, and phased-out
  materials stop being consumed and age into dead stock. Today's stock is split into
  batches with receipt, retest and expiry dates; about 75,000 warehouse tasks and 4,300
  production reservations fill two years.
- **Transform:** SQL models classify every material at every month end, place every batch
  on its expiry and retest timeline, and count reservation SLA days on a working-day
  calendar.
- **Serve:** marts are exported as JSON; the batch part ships one row per batch, which the
  browser only sums into the view the filters ask for.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Definitions

- **Movement:** fast when consumed in the last 3 months, slow when in the last 12, dead
  otherwise.
- **Over stock:** stock above six months of the average consumption of the last six months.
- **Stock-out:** no stock at a month end while the next month still needs the material.
- **Retest and expiry:** raw materials are re-tested twelve months after receipt; every
  batch has an expiry date from its shelf life.
- **Task times:** transfer-order create to confirm, and confirm to goods issue, in work
  hours as the source system records them.
- **Reservation SLA:** working days, weekends excluded, from the reservation to the last
  required part (raw material, packaging) being issued. On time within 3 days.

## Design decisions

- **One timeline for expiry and retest.** The original split upcoming expiries and retests
  over two pages and four charts each. Here one chart shows what is already past and what
  comes due in each of the next twelve months, with filters for the date and the measure.
- **Movement as an ordered scale.** Fast, slow and dead are steps of one scale, so they use
  one hue from light to dark rather than unrelated colours.
- **Past due stands out.** Expired stock and overdue retests use the reserved alert colour,
  always with a label, and lead the list of batches to act on.
- **Snapshots are labelled.** Batches, bins and open reservations describe today; their
  charts say so and ignore the year filter.
- **Bars instead of pies.** Material type, occupancy, retest and reservation statuses were
  pies in the original; here they are bars or tables.

## Data quality

The pipeline is covered by tests that run before every deploy: batches add up to each
material's stock today, no batch was received in the future or expires before it arrived,
every material has exactly one movement status per month end, warehouse task times are
never negative, occupied bins never exceed the bins in an area, reservation SLA days follow
the working-day calendar, and the generator is byte-for-byte reproducible.
