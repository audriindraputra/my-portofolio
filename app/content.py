"""Loading and validating the site content in content/."""

import datetime as dt
from pathlib import Path

import yaml
from flask import current_app
from flask_flatpages import FlatPages, Page

SITE_REQUIRED_KEYS = ("name", "role", "tagline", "summary", "contact", "experience", "skills")
PROJECT_REQUIRED_FIELDS = ("title", "kind", "summary", "stack", "date")


def load_site() -> dict:
    """Read content/site.yaml, failing loudly if a required section is missing."""
    path = Path(current_app.config["CONTENT_DIR"]) / "site.yaml"
    with path.open(encoding="utf-8") as f:
        site = yaml.safe_load(f) or {}
    missing = [key for key in SITE_REQUIRED_KEYS if not site.get(key)]
    if missing:
        raise ValueError(f"{path}: missing required keys: {', '.join(missing)}")
    return site


def get_pages() -> FlatPages:
    return current_app.extensions["flatpages"][None]


def validate_project(page: Page) -> None:
    """Raise a readable error for a project file with incomplete front matter."""
    source = f"content/projects/{page.path}.md"
    missing = [field for field in PROJECT_REQUIRED_FIELDS if not page.meta.get(field)]
    if missing:
        raise ValueError(f"{source}: missing front matter fields: {', '.join(missing)}")
    for field in ("stack", "rebuild_stack"):
        if field in page.meta and not isinstance(page.meta[field], list):
            raise ValueError(f"{source}: '{field}' must be a list, e.g. [Python, Airflow]")
    if not isinstance(page.meta["date"], dt.date):
        raise ValueError(f"{source}: 'date' must be written as YYYY-MM-DD")


def published_projects() -> list[Page]:
    """All valid, non-draft projects, newest first."""
    projects = []
    for page in get_pages():
        validate_project(page)
        if not page.meta.get("draft", False):
            projects.append(page)
    return sorted(projects, key=lambda page: page.meta["date"], reverse=True)


def project_groups(projects: list[Page]) -> list[tuple[str, list[Page]]]:
    """Projects grouped by kind (Dashboard, Data pipeline, ...); the newest group first."""
    groups: dict[str, list[Page]] = {}
    for page in projects:  # already newest first, so dict order follows the newest project
        groups.setdefault(page.meta["kind"], []).append(page)
    return list(groups.items())
