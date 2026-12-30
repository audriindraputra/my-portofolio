title: Internal audit performance
kind: Dashboard
summary: A four-page Power BI report for an internal audit team, rebuilt for the web as three parts on synthetic data, from audits completed to findings resolved.
stack: [SQL Server, Excel, SSAS, DAX, Power BI]
rebuild_stack: [Python, DuckDB, SQL, JavaScript]
date: 2026-11-04
dashboard: internal-audit
card_summary: "Tracks whether clinic audits are on plan, what they find, and how fast findings are fixed."
card_stack: [SQL Server, Excel, SSAS, Power BI]
glance:
  problem: "Management wanted to know if audits were on plan, what they found and whether clinics fixed it in time."
  my_part: "Built the Power BI report at work, then the Python and SQL pipeline and dashboard for this web version."
  solution: "Three dashboard parts on synthetic data, from audits completed to findings resolved."

## The problem

An internal audit team visits every clinic in a network and audits six areas: pharmacy,
cash management, health and safety, membership, medical practice and regulatory
compliance. Management wanted one report that answered three questions:

- **Coverage:** are the audits on plan, and has every clinic been visited this year?
- **Findings:** what do the audits find, where, and is it getting better than last year?
- **Resolution:** do clinics fix their findings within 7 days of receiving the report?

The original is a four-page Power BI report on a live connection to an SSAS model. This
page rebuilds all of it. **All data shown here is synthetic**: the clinic network is
fictional, and clinics are named after the real places they would sit in.

## Original vs. this rebuild

The web version keeps the layers of the original and swaps each one for a tool that runs
without a server:

| Layer | Original report | This page |
|---|---|---|
| Sources | SQL Server and Excel files | CSV extracts from a seeded Python script (synthetic) |
| Model and measures | SSAS model with DAX measures | SQL staging tables and marts in DuckDB |
| Report | Power BI on a live connection to SSAS | JavaScript dashboard on GitHub Pages |
| Scope | Four pages | All of it, as three parts |

The questions and the measure logic come from the Power BI original; changes to the layout
are listed under *Design decisions*. A static site has no server to run SQL Server or SSAS
on, so this version uses DuckDB, a database that runs inside the Python build itself. Its
SQL models play the part of the SSAS model and its DAX measures: every measure is defined
once, and the dashboard only reads it.

## How the web version is built

```
generate.py ──► raw CSV extracts ──► DuckDB ──► staging ──► marts ──► JSON ──► dashboard
(seeded)        clinics, audits,              typed       KPIs, quarters,     (this page)
                findings                      copies      types, resolution
```

- **Generate:** a seeded Python script produces 87 clinics in six areas, about 240
  audits and 1,170 findings. Larger clinic formats carry more audit scope and so more
  findings, remote areas take longer to close findings, a few regulatory findings stall
  for weeks, and a clinic with many findings gets a follow-up audit.
- **Transform:** SQL models in DuckDB roll findings up to one row per audit with a
  resolution status, then build every measure once: KPIs, quarterly trends, findings by
  type, area and clinic type, and the year-over-year comparison.
- **Serve:** every year and area combination is pre-computed with `GROUPING SETS`, so the
  browser only selects a slice and draws it. No measure is re-implemented in JavaScript.
- **Build:** GitHub Actions runs the pipeline, its data-quality tests and the static site
  build on every push.

## Design decisions

- **Three parts instead of four pages.** Every page of the original repeated the same
  per-quarter, per-area and per-clinic-type charts. The year-over-year page now lives
  inside the findings part, next to the numbers it compares.
- **Like-for-like comparisons.** A year in progress is compared with the same stretch of
  the previous year, not the whole of it. Otherwise every year to date looks like an
  improvement simply because it is shorter.
- **Rates, not raw counts, across groups.** An area audited twice as often raises twice as
  many findings. Areas and clinic types are compared on findings per audit, with the
  counts in the tooltip and table.
- **Bars instead of a pie.** The six finding types are ranked bars on one baseline, which
  shows small differences that pie slices hide.
- **Resolution defined once.** An audit is resolved when its last finding is closed, and on
  time when that happens within 7 days of the report. Open audits are split into within
  and past the deadline, so the overdue ones are listed first.
- **Status colours only for status.** Green, orange, yellow and red appear only on the
  resolution charts, always with a label. Everything else uses the ordinary series colours.

## Data quality

The pipeline is covered by tests that run before every deploy: findings only belong to
audits, no finding is resolved before its report was sent, every audit with findings has
exactly one resolution status, the year-over-year comparison stops at the same date in
both years, area slices add up to the total, and the generator is byte-for-byte
reproducible.
