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
if required fields (`title`, `summary`, `stack`, `date`) are missing.

## Checks

```bash
uv run pytest                            # build, broken links, drafts, content validation
uv run ruff check . && uv run ruff format --check .
```

## Deployment

Every push to `main` runs lint, tests and the build, then publishes `build/` to GitHub Pages
(`.github/workflows/deploy.yml`).

One-time setup: the repository must be public (free plan), and under
**Settings → Pages → Build and deployment → Source** choose **GitHub Actions**.

The site address lives in `app/config.py` (`SITE_URL`). Change it there when moving to a
custom domain.
