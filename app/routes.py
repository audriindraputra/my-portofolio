import re
from pathlib import Path

from flask import Blueprint, Response, abort, current_app, render_template, url_for

from .content import get_pages, next_project, published_projects, validate_project

bp = Blueprint("site", __name__)


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/projects/<slug>/")
def project(slug):
    page = get_pages().get_or_404(slug)
    validate_project(page)
    if page.meta.get("draft", False):
        abort(404)
    dashboard = page.meta.get("dashboard")
    if dashboard:
        data_file = Path(current_app.static_folder) / "data" / f"{dashboard}.json"
        if not data_file.is_file():
            raise FileNotFoundError(
                f"{data_file} is missing; run `uv run python freeze.py` to build the data"
            )
    # The section list beside a case study; the "toc" Markdown extension adds the ids.
    headings = re.findall(r'<h2 id="([^"]+)">(.+?)</h2>', page.html)
    return render_template(
        "project.html", page=page, headings=headings, next_page=next_project(page)
    )


# GitHub Pages serves /404.html for unknown paths, so it is frozen as a normal page.
@bp.route("/404.html")
def not_found_page():
    return render_template("404.html")


@bp.app_errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@bp.route("/sitemap.xml")
def sitemap():
    urls = [url_for("site.index", _external=True)]
    urls += [
        url_for("site.project", slug=page.path, _external=True) for page in published_projects()
    ]
    return Response(render_template("sitemap.xml", urls=urls), mimetype="application/xml")


@bp.route("/robots.txt")
def robots():
    return Response(render_template("robots.txt"), mimetype="text/plain")
