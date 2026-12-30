title: Market coverage and expansion opportunities
kind: Dashboard
summary: A Power BI report on how much of the outlet market is already a customer and which cities hold the remaining opportunity, rebuilt for the web on synthetic data.
stack: [SQL Server, Excel, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-03
dashboard: market-coverage
card_summary: "Shows what share of outlets are already customers, and which cities to expand into next."
card_stack: [SQL Server, Excel, SSAS, Power BI]
glance:
  problem: "The commercial team needed to know how much of the market was already buying and where to expand next."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "Coverage trends and a city map on synthetic data that separates tapped, untapped and unmapped cities."

## The problem

A distributor's commercial team needed to know how much of the outlet market (pharmacies,
beauty clinics and beauty retailers) was already buying from them, and where to expand
next. Three questions drove the report:

- **Coverage:** what share of the outlets in the market are registered customers, and is
  that share growing?
- **Mix:** which channels, segments and platforms are under-covered?
- **Expansion:** which cities are *tapped* (buying), *untapped* (outlets known, none
  buying) or *white space* (no outlet mapped yet)?

The original is an eleven-page Power BI report on a live connection to an SSAS model.
This page rebuilds two of those pages. **All data shown here is synthetic**: outlet names
and the company are fictional, while the cities and their coordinates are real.

## Original vs. this rebuild

The web version keeps the layers of the original and swaps each one for a tool that runs
without a server:

| Layer | Original report | This page |
|---|---|---|
| Sources | SQL Server and Excel files | CSV extracts from a seeded Python script (synthetic) |
| Model and measures | SSAS model with DAX measures | SQL staging tables and marts in DuckDB |
| Report | Power BI on a live connection to SSAS | JavaScript dashboard on GitHub Pages |
| Scope | Eleven pages | Two of those pages |

The questions and the measure logic come from the Power BI original; changes to the layout
are listed under *Design decisions*. A static site has no server to run SQL Server or SSAS
on, so this version uses DuckDB, a database that runs inside the Python build itself. Its
SQL models play the part of the SSAS model and its DAX measures: every measure is defined
once, and the dashboard only reads it.

## How the web version is built

```
generate.py ──► raw CSV extracts ──► DuckDB ──► staging ──► marts ──► JSON ──► dashboard
(seeded)        cities, outlets,              typed       coverage,           (this page)
                invoices                      copies      revenue, status
```

- **Generate:** a seeded Python script produces 56 cities, about 4,900 outlets and
  35,000 invoices with realistic structure: market size by city tier, higher
  registration rates for key accounts, a pre-Lebaran stock-up every March and
  cities that are first mapped mid-way through the period.
- **Transform:** SQL models in DuckDB follow the star schema of the original model and
  define every measure once: month-end coverage snapshots, coverage by channel, segment, platform
  and city, revenue by month and the city penetration status.
- **Serve:** every filter combination is pre-computed with `GROUPING SETS`, so the
  browser only selects a slice and draws it. No measure is re-implemented in JavaScript.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Design decisions

- **No dual axis.** The original "trend market coverage" visual combined revenue columns
  and a coverage line on two y-axes. Two scales on one plot suggest a correlation the
  data does not show, so it became two charts that share the same months.
- **Bars instead of pies.** Coverage by channel, segment and platform are rates to
  compare, which ranked bars on a common baseline show more precisely than pie slices.
- **Penetration as an ordered scale.** Tapped, untapped and white space are steps of one
  scale, so they use one hue from light to dark instead of traffic-light colours, and
  every chart has a table view for readers who cannot rely on colour.
- **Filters that never empty a chart.** Picking a channel or island highlights it in its
  own breakdown instead of reducing that chart to a single bar.

## Data quality

The pipeline is covered by tests that run before every deploy: outlets are never
registered before they are mapped, invoices only belong to registered outlets, a city
is white space exactly when it has no mapped outlets, coverage stays between 0 and 1,
and the generator is byte-for-byte reproducible.
