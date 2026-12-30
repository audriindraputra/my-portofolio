title: Real-time event processing for a rewards app
kind: Data pipeline
summary: An event-driven Go service on RabbitMQ that validates user actions and updates points within seconds, with Airflow reconciliation as the safety net.
stack: [Go, RabbitMQ, PostgreSQL, Elasticsearch, BigQuery, Airflow]
date: 2026-11-20
explainer: realtime-events
featured: 1
card_summary: "Validates user actions and updates points within seconds, with a batch job that repairs anything missed."
card_stack: [Go, RabbitMQ, PostgreSQL, Airflow]
glance:
  problem: "Points, spam checks and predictions had to follow each user action within seconds, without slowing the app."
  my_part: "Worked in the data team that owned the service, end to end."
  solution: "A Go service reads events from RabbitMQ and writes the results; scheduled Airflow jobs correct anything it missed."
preview_alt: "Architecture diagram: RabbitMQ queues feed a Go service, which writes to three databases."

## The problem

A consumer app rewards its users with points for reviews and daily missions. Several things
had to happen soon after a user acted, and none of them belonged in the backend's request:

- **Gender prediction:** when a user signs up without a gender, predict one with the Data
  Science team's model.
- **Spam checks:** every review goes through the Data Science spam model before it counts.
- **Points:** valid reviews and completed missions earn points. Counting them in the backend
  made requests far too slow.

The results had to reach three places: PostgreSQL for user data, Elasticsearch for search and
core app data, and BigQuery for reporting. As the data team, we owned the service that did all
of this, with a peak of around 100 messages a second.

The diagram above is drawn from that system. Names and numbers in it are illustrative.

## Architecture

- **Backend:** commits the user's action to PostgreSQL, and only after the commit succeeds
  publishes a message to RabbitMQ.
- **Queues per task category:** `gender_predict`, `spam_check` and `points` each have their
  own queue and consumer, so a slow category never holds up a fast one.
- **Go data service:** always listening. It routes each message to its task, runs it, calls
  the Data Science API where needed, and writes the results to PostgreSQL and Elasticsearch,
  with BigQuery loaded in batches.
- **Safety net:** a failed task sends a webhook alert to the office chat, and an Airflow job
  per category reconciles the results: daily, weekly for heavy tasks, or on demand.

## Design decisions

- **Tasks recompute and overwrite, never add.** A task never runs `points = points + 10`; it
  recomputes the total from every valid review and mission and writes it. A predicted gender
  is written, not appended. Running any task twice gives the same result as running it once,
  so duplicate messages are harmless.
- **Concurrency follows the cost of the task.** Light tasks get several workers; the heavy
  points task gets one, so it never competes with itself for the same user's data.
- **Acknowledge on receipt, repair with reconciliation.** Messages are acknowledged as soon as
  they arrive, which keeps the service simple and free of retry storms. The price is that a
  task that fails, or a service that stops mid-task, does not get the message again. The alert
  and the Airflow reconciliation cover exactly that gap.
- **Commit first, then publish.** A message never announces data that was not saved. If
  publishing fails after the commit, the reconciliation job still picks the change up.
- **Clear ownership of the models.** Gender prediction and spam rules belong to the Data
  Science team behind their own API. The data service only calls it, so either side can
  change without the other.
- **Batched loads to BigQuery.** Fresh results are ready to query in PostgreSQL and
  Elasticsearch within seconds. Scheduled reports do not need that, so BigQuery is loaded
  in batches.

## Trade-offs

This design is fast in the normal case and correct in the end, rather than correct at every
moment. For a small app at around 100 messages a second, that was the right balance: no
outbox table, retry queues or exactly-once machinery to run, and a reconciliation job that
the team already understood and could trigger by hand. A larger system, or one where a missed
update cost money immediately, would justify those extra parts.

## What this shows

Real-time and batch processing working as one system: the queue path for speed, the Airflow
path for correctness, and idempotent tasks that make it safe for both to write the same data.
