"""Loading and validating the site content in content/."""

import datetime as dt
from pathlib import Path

import yaml
from flask import current_app
from flask_flatpages import FlatPages, Page

SITE_REQUIRED_KEYS = ("name", "role", "tagline", "summary", "contact", "experience", "skills")
PROJECT_REQUIRED_FIELDS = ("title", "kind", "summary", "stack", "date")
GLANCE_FIELDS = ("problem", "my_part", "solution")


def load_site() -> dict:
    """Read content/site.yaml, failing loudly if a required section is missing."""
    path = Path(current_app.config["CONTENT_DIR"]) / "site.yaml"
    with path.open(encoding="utf-8") as f:
        site = yaml.safe_load(f) or {}
    missing = [key for key in SITE_REQUIRED_KEYS if not site.get(key)]
    if missing:
        raise ValueError(f"{path}: missing required keys: {', '.join(missing)}")
    cv = site["contact"].get("cv")
    if cv and not str(cv).startswith("https://"):
        raise ValueError(f"{path}: 'contact.cv' must be a link that starts with https://")
    return site


def get_pages() -> FlatPages:
    return current_app.extensions["flatpages"][None]


def validate_project(page: Page) -> None:
    """Raise a readable error for a project file with incomplete front matter."""
    source = f"content/projects/{page.path}.md"
    missing = [field for field in PROJECT_REQUIRED_FIELDS if not page.meta.get(field)]
    if missing:
        raise ValueError(f"{source}: missing front matter fields: {', '.join(missing)}")
    for field in ("stack", "rebuild_stack", "card_stack"):
        if field in page.meta and not isinstance(page.meta[field], list):
            raise ValueError(f"{source}: '{field}' must be a list, e.g. [Python, Airflow]")
    if not isinstance(page.meta["date"], dt.date):
        raise ValueError(f"{source}: 'date' must be written as YYYY-MM-DD")
    if not isinstance(page.meta.get("featured", 0), int):
        raise ValueError(f"{source}: 'featured' must be a number, its position on the home page")
    if page.meta.get("preview_alt"):
        for theme in ("light", "dark"):
            picture = f"img/previews/{page.path}-{theme}.webp"
            if not (Path(current_app.static_folder) / picture).is_file():
                raise ValueError(
                    f"{source}: 'preview_alt' needs app/static/{picture} (see tools/previews.py)"
                )
    glance = page.meta.get("glance")
    if glance is not None and not (
        isinstance(glance, dict) and all(glance.get(key) for key in GLANCE_FIELDS)
    ):
        raise ValueError(f"{source}: 'glance' needs {', '.join(GLANCE_FIELDS)}")


def published_projects() -> list[Page]:
    """All valid, non-draft projects, newest first."""
    projects = []
    for page in get_pages():
        validate_project(page)
        if not page.meta.get("draft", False):
            projects.append(page)
    return sorted(projects, key=lambda page: page.meta["date"], reverse=True)


def split_featured(projects: list[Page]) -> tuple[list[Page], list[Page]]:
    """Featured projects in their `featured` order, then all the others, newest first."""
    featured = [page for page in projects if page.meta.get("featured")]
    others = [page for page in projects if not page.meta.get("featured")]
    return sorted(featured, key=lambda page: page.meta["featured"]), others


def next_project(page: Page) -> Page | None:
    """The project after this one in home page order, wrapping round at the end."""
    featured, others = split_featured(published_projects())
    ordered = featured + others
    if len(ordered) < 2:
        return None
    index = [other.path for other in ordered].index(page.path)
    return ordered[(index + 1) % len(ordered)]
