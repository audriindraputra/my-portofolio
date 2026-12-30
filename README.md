# my-portofolio

Personal portfolio of Muhammad Audri Indraputra, Data Engineer.

Built with **Flask**, frozen into static HTML with **Frozen-Flask**, and deployed to
**GitHub Pages** by GitHub Actions. No server runs in production.

```
content/ (YAML + Markdown) → Flask + Jinja templates → Frozen-Flask → build/ → GitHub Pages
```

## Requirements

- [uv](https://docs.astral.sh/uv/) (installs the right Python version and dependencies)

## Local development

```bash
uv sync                                  # install dependencies
uv run python -m pipelines                # build every dashboard's data (~10 s)
uv run flask --app app run --debug       # live preview at http://localhost:5000
```

Content edits show up on browser refresh; Python changes restart the server automatically.

To check the exact production build, including the `/my-portofolio/` path prefix:

```bash
uv run python freeze.py --serve          # http://localhost:8000/my-portofolio/
```

## Editing content

| What | Where |
|---|---|
| Profile, experience, skills, education, contact | `content/site.yaml` |
| Project case studies | `content/projects/<slug>.md`, one file per project |
| Layout (HTML) | `app/templates/` |
| Styling and scripts | `app/static/` |

To add a project, copy `content/projects/example-case-study.md`, rename it (the file name
becomes the URL), fill it in and remove `draft: true`. The build fails with a clear message
if required fields (`title`, `kind`, `summary`, `stack`, `date`) are missing. `kind` labels the
project's card (e.g. `Dashboard`, `Data pipeline`).

Optional fields shape how a project is presented:

- `featured: 1` puts it under *Featured projects*, in that position; the rest follow, newest first.
- `card_summary` and `card_stack` are the short text and tags on the home page card. Without
  them the card uses `summary` and the first four tools of `stack`.
- `glance` (`problem`, `my_part`, `solution`) fills the *At a glance* box on the project page.

A case study can carry one interactive part above its text:

- `dashboard: <name>` draws `app/templates/dashboards/<name>.html` with
  `app/static/js/dashboards/<name>.js`, fed by `app/static/data/<name>.json` from a pipeline.
- `explainer: <name>` draws `app/templates/explainers/<name>.html` with
  `app/static/js/explainers/<name>.js`, for diagrams that need no data.

## Data pipelines

Each dashboard on a case study has its own pipeline, registered in `pipelines/build.py`
under the same name as the case study's `dashboard` field:

| Pipeline | Case study |
|---|---|
| `pipelines/market_coverage/` | *Market coverage & white-space analysis* |
| `pipelines/internal_audit/` | *Internal audit performance* |
| `pipelines/procurement/` | *Supplier delivery performance (OTIF)* |
| `pipelines/forecast/` | *Production forecast accuracy* |
| `pipelines/manufacturing/` | *Manufacturing: orders, machines and returns* |
| `pipelines/warehouse/` | *Warehouse: stock, batches, operations and reservations* |

```
generate.py → data/<pipeline>/raw/*.csv → DuckDB (sql/01_staging, sql/02_marts)
            → export.py → app/static/data/<dashboard>.json → js/dashboards/<dashboard>.js
```

- Run one with `uv run python -m pipelines.<pipeline>`; `freeze.py` runs them all.
- Charts shared by every dashboard live in `app/static/js/viz.js`.
- All data is synthetic and seeded, so every run produces identical files.
- The raw CSVs in `data/market_coverage/raw/` can be loaded into Power BI as-is.
- `freeze.py` runs the pipeline before every build; both output folders are git-ignored.
- `basemap.json` (Indonesia outline from Natural Earth) is committed; rebuild it with
  `uv run python -m pipelines.market_coverage.basemap <ne_50m_admin_0_countries.geojson>`.

## Checks

```bash
uv run pytest                            # build, broken links, drafts, content, data quality
uv run ruff check . && uv run ruff format --check .
```

## Deployment

Every push to `main` runs lint, tests and the build, then publishes `build/` to GitHub Pages
(`.github/workflows/deploy.yml`).

One-time setup: the repository must be public (free plan), and under
**Settings → Pages → Build and deployment → Source** choose **GitHub Actions**.

The site address lives in `app/config.py` (`SITE_URL`). Change it there when moving to a
custom domain.
