title: Supplier delivery performance (OTIF)
kind: Dashboard
summary: A Power BI report on how reliably suppliers deliver, rebuilt for the web on synthetic data, with a monthly trend, a supplier ranking and the PO lines a buyer should chase.
stack: [SAP HANA, SQL Server, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-05
dashboard: procurement
card_summary: "Shows how reliably suppliers deliver on time and in full, and which order lines to chase."
card_stack: [SAP HANA, SQL Server, SSAS, Power BI]
glance:
  problem: "Late or short deliveries hold up production, and buyers needed to see which suppliers cause them."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "On-time and in-full rates by month and supplier on synthetic data, down to the order lines to chase."

## The problem

A purchasing team buys raw materials, packaging and finished goods from a few dozen
suppliers. When a delivery is late or short, production waits. The team needed to see
how reliably each supplier delivers, measured per purchase-order line:

- **On time:** was the last goods receipt on or before the delivery date?
- **In full:** did the received quantity cover the ordered quantity?
- **OTIF:** both at once, the headline measure.
- **Quality:** what share of the inspected quantity passed inspection?

The original Power BI report shows these four rates as cards, a table by material
category and a detail table of PO lines. **All data shown here is synthetic**: suppliers
are numbered rather than named, and PO numbers and material categories only follow SAP
conventions.

## Original vs. this rebuild

The web version keeps the layers of the original and swaps each one for a tool that runs
without a server:

| Layer | Original report | This page |
|---|---|---|
| Source | SAP purchasing, goods receipt and quality data on SAP HANA | CSV extracts from a seeded Python script (synthetic) |
| Warehouse | SQL Server | SQL staging tables in DuckDB |
| Model and measures | SSAS model with DAX measures | SQL marts in DuckDB |
| Report | Power BI on a live connection to SSAS | JavaScript dashboard on GitHub Pages |

The four measures and the detail table come from the original. The monthly trend, the
supplier ranking, the comparison with last year and the "lines to chase" view are new in
this version.

## How the web version is built

```
generate.py ──► raw CSV extracts ──► DuckDB ──► staging ──► marts ──► JSON ──► dashboard
(seeded)        suppliers,                    typed       KPIs, months,       (this page)
                PO lines                      copies      suppliers, issues
```

- **Generate:** a seeded Python script produces 28 suppliers and about 7,200 PO lines
  over almost three years. Each supplier has its own tendency to deliver late, short or
  with defects; short deliveries often arrive in two receipts, and reliability improves
  once supplier reviews start.
- **Transform:** one SQL model flags every PO line once (due, on time, in full, OTIF, and
  the issue to chase), and every mart counts those flags. A rate is never defined twice.
- **Serve:** every year and category combination is pre-computed with `GROUPING SETS`;
  the browser only divides the counts it receives.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Design decisions

- **Judge a line only once it is due.** A line whose delivery date has not passed yet is
  neither late nor short, so it stays out of every rate instead of dragging it down.
- **Not delivered counts as a miss.** A due line with nothing received is neither on time
  nor in full. Leaving it out would reward the suppliers that fail worst.
- **Like-for-like comparisons.** A year in progress is compared with the same stretch of
  the previous year, so a short year is not mistaken for a better one.
- **Rank only suppliers with enough lines.** A supplier with five lines can swing from 40%
  to 100% on one delivery, so the ranking needs at least 20 due lines; the table still
  lists everyone.
- **From rates to actions.** The second part lists the lines behind a low rate, most urgent
  first, so a buyer knows which supplier to call and about which PO.

## Data quality

The pipeline is covered by tests that run before every deploy: no goods receipt comes
before its order, rejected quantity never exceeds what was inspected, every due line has
exactly one issue, OTIF is never higher than on time or in full, category slices add up to
the total, the year-over-year comparison stops at the same date in both years, and the
generator is byte-for-byte reproducible.
