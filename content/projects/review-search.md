title: Search for a food review app
kind: Search engine
summary: Elasticsearch indices and Query DSL search for a food review app, from typo-tolerant search across posts, outlets and promos to keeping every index in sync with PostgreSQL.
stack: [Elasticsearch, Query DSL, Go, PostgreSQL, Airflow]
date: 2026-11-21
explainer: review-search
featured: 4
card_summary: "Typo-tolerant search across posts, outlets and promos, kept in sync with PostgreSQL."
card_stack: [Elasticsearch, Query DSL, Go, PostgreSQL]
glance:
  problem: "People search fast and misspell, across posts, outlets, users and promos, and results had to stay quick as data grew."
  my_part: "Owned the Elasticsearch side: index design, data freshness and search logic."
  solution: "Search-shaped indices with typo tolerance and synonyms, updated in real time and refreshed on a schedule."
preview_alt: "Outlets found for the word nasgor, the most relevant first."

## The problem

A food review app works like a map review site, but its reviews look like photo posts: a
dish, a picture, a caption, likes. People search it constantly, for a dish they saw going
viral, a restaurant, a friend's account or this week's vouchers, and they type fast and
misspell. Many screens also read the app's core data, such as outlet pages, review feeds
and promo lists, and those reads had to stay fast as the data grew.

I owned the Elasticsearch side end to end: index design, keeping the data fresh, and the
search logic in Query DSL.

The playground above runs on invented data in the browser. Its ranking is simplified to show
the logic; it is not Elasticsearch's own scoring.

## What can be searched

| Index | One document holds |
|---|---|
| `reviews` | The post: dish, caption, author, outlet and merchant names, likes, rating, date |
| `outlets` | One branch: its merchant, area, cuisine, dishes, rating, review count, popularity |
| `merchants` | The brand behind many outlets, so a search can return the brand rather than every branch |
| `users` | Username, display name, bio, followers |
| `promos` | Promos and vouchers: title, merchant, code, validity |

## Design decisions

- **Documents are built whole.** An outlet document already holds its merchant, dishes,
  rating and review count; a review holds its outlet and merchant names. A search reads one
  document and never joins tables, which is what makes it fast where the same query in
  PostgreSQL needs several joins and `LIKE` scans.
- **Merchant and outlet are separate indices.** Searching a brand can show the brand once,
  with its outlets behind it, instead of a wall of near-identical branches.
- **Forgiving matching.** `fuzziness: AUTO` accepts one typo in a short word and two in a
  long one; the first letter must match, which keeps typo matches sensible. A synonym filter
  maps everyday shorthand, such as "nasgor" to "nasi goreng".
- **Search as you type.** The last word of a query matches as a prefix, so results appear
  before the word is finished.
- **One request, every tab.** A single search runs across all indices; an aggregation counts
  hits per index for the tabs, and a post filter narrows the results to the chosen tab
  without changing those counts.
- **Sorting for people, not only relevance.** Besides relevance, results sort by popularity,
  rating or date, with relevance as the tie-breaker.

## Keeping the indices fresh

PostgreSQL stays the source of truth. The Go data service from the
[real-time event processing](../realtime-events/) project updates documents as users act, for
example re-ranking an outlet the moment it gets a new review. Airflow refreshes the indices on
a schedule, daily and weekly for the heavier ones, rewriting documents from PostgreSQL so
anything the real-time path missed is corrected.
