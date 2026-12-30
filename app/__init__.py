import datetime as dt
from pathlib import Path

from flask import Flask
from flask_flatpages import FlatPages
from flask_frozen import Freezer

from . import config
from .content import load_site, published_projects, split_featured
from .routes import bp

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.update(
        CONTENT_DIR=PROJECT_ROOT / "content",
        FREEZER_BASE_URL=config.SITE_URL,
        FREEZER_DESTINATION=PROJECT_ROOT / "build",
        FLATPAGES_EXTENSION=".md",
        FLATPAGES_MARKDOWN_EXTENSIONS=["fenced_code", "tables"],
        # Re-read changed files on every request so edits show up without a restart.
        FLATPAGES_AUTO_RELOAD=True,
        # Surface content errors (e.g. a broken project file) as-is when freezing,
        # instead of a generic "500 INTERNAL SERVER ERROR".
        PROPAGATE_EXCEPTIONS=True,
    )
    app.config.update(overrides or {})
    app.config["FLATPAGES_ROOT"] = str(Path(app.config["CONTENT_DIR"]) / "projects")

    # One instance per app: both extensions cache state on the instance itself.
    FlatPages(app)
    freezer = Freezer(app)
    app.extensions["freezer"] = freezer

    @freezer.register_generator
    def project():
        for page in published_projects():
            yield "site.project", {"slug": page.path}

    app.register_blueprint(bp)

    @app.context_processor
    def inject_content():
        projects = published_projects()
        featured, others = split_featured(projects)
        return {
            "site": load_site(),
            "projects": projects,
            "featured_projects": featured,
            "other_projects": others,
            "current_year": dt.date.today().year,
        }

    return app
