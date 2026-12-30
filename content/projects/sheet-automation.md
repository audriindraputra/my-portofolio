title: Spreadsheet-triggered publishing with Airflow
kind: Workflow automation
summary: A Google Sheets button, an Apps Script call and an Airflow DAG that let the operations team publish vouchers, promos, campaigns and events themselves, with no internal tool to build.
stack: [Google Sheets, Apps Script, Airflow, Airflow REST API, Python, PostgreSQL]
date: 2026-11-22
explainer: sheet-automation
card_summary: "A button in Google Sheets that lets the operations team publish vouchers and promos themselves."
card_stack: [Google Sheets, Apps Script, Airflow, Python]
glance:
  problem: "Every new voucher, promo or event had to wait for a developer to put it in the app's database."
  my_part: "Built the sheet button, the script behind it and the Airflow workflow."
  solution: "The team fills in a row and presses a button; Airflow validates it, publishes it and writes the result back."

## The problem

The operations team kept needing new vouchers, promos, campaigns and in-app events, and each
one had to reach the app's database correctly. The usual answer is an internal admin tool,
but the developers had no time to build one, and every request through them meant waiting.

The team already planned everything in Google Sheets. So the sheet became the tool.

## How it works

1. The team fills in a row: for a voucher, its code, title, discount, dates and quota.
2. They set the row's **job status** to *to do* and press the **Run jobs** button in the sheet.
3. The button runs an Apps Script that marks those rows *running* and calls the Airflow REST
   API to start the DAG for that sheet, passing which rows to process.
4. The DAG reads the rows, validates them, inserts the valid ones into the app database and
   writes each row's result back to the sheet: *done*, or *failed* with the reason.

Promos, campaigns and events work the same way, each with its own tab and DAG.

The demo above runs in the browser on invented vouchers. The request it shows and the steps of
the DAG follow the real flow.

## Design decisions

- **Use the tool people already have.** No new screens to build, learn or maintain: the
  operations team keeps its spreadsheet, and the button is the only new thing they see.
- **Status as the contract.** The job status column is the whole interface. *to do* asks for
  work, *running* means it is in hand, and *done* or *failed* is the answer, written back to
  the same row so nobody has to ask anyone.
- **Lock before triggering.** Rows are marked *running* before Airflow is called, so pressing
  the button twice cannot publish the same voucher twice.
- **Validate before anything is written.** Required fields, start and end dates and voucher
  codes that already exist are checked first. A bad row fails on its own with a readable
  reason; the good rows in the same run still go through.
- **Airflow for the careful part.** Triggering a DAG through its REST API gives every run a
  log, retries and a history, which a script inside a spreadsheet could never offer.

## What this shows

Workflow automation that removes a bottleneck between teams: an event-triggered pipeline that
non-technical users start themselves, with validation and feedback built in.
