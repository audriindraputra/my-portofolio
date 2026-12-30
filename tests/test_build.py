import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml

from app import PROJECT_ROOT

from .conftest import BASE_PATH, BASE_URL

PUBLISHED_PROJECT = """\
title: Demo pipeline
kind: Data pipeline
summary: A pipeline used only by the test suite.
stack: [Python, Airflow]
date: 2026-10-01

## The problem

Body text.
"""


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src", "data-src") and value:
                self.links.append(value)
            elif name == "id" and value:
                self.ids.add(value)


def parse(path: Path) -> LinkCollector:
    collector = LinkCollector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector


def url_path_to_file(build_dir: Path, url_path: str) -> Path:
    relative = url_path.removeprefix(BASE_PATH)
    if relative == "" or relative.endswith("/"):
        relative += "index.html"
    return build_dir / relative


def test_real_content_builds(build):
    out = build(PROJECT_ROOT / "content")

    for expected in ("index.html", "404.html", "sitemap.xml", "robots.txt", "static/css/style.css"):
        assert (out / expected).is_file(), expected
    # The example case study is a draft and must not be published.
    assert not (out / "projects" / "example-case-study").exists()
    assert "Example case study" not in (out / "index.html").read_text(encoding="utf-8")
    # Dashboard case studies ship with their data and script, labelled as synthetic.
    assert (out / "static" / "js" / "dashboard.js").is_file()
    dashboards = {  # case-study slug: dashboard name
        "market-coverage": "market-coverage",
        "internal-audit": "internal-audit",
        "procurement": "procurement",
        "forecast-accuracy": "forecast",
        "manufacturing": "manufacturing",
        "warehouse": "warehouse",
    }
    for slug, dashboard in dashboards.items():
        page = (out / "projects" / slug / "index.html").read_text(encoding="utf-8")
        assert "Synthetic data." in page, dashboard
        assert f'data-dashboard="{dashboard}"' in page, dashboard
        assert (out / "static" / "data" / f"{dashboard}.json").is_file(), dashboard
        assert (out / "static" / "js" / "dashboards" / f"{dashboard}.js").is_file(), dashboard
    # Explainer case studies ship their diagram and script, and appear in their own group.
    explainer = (out / "projects" / "realtime-events" / "index.html").read_text(encoding="utf-8")
    assert 'data-explainer="realtime-events"' in explainer
    assert (out / "static" / "js" / "explainers" / "realtime-events.js").is_file()
    home = (out / "index.html").read_text(encoding="utf-8")
    # The pipelines in the hero sum up all the work: every row is shown, none is a link.
    site = yaml.safe_load((PROJECT_ROOT / "content" / "site.yaml").read_text(encoding="utf-8"))
    hero, projects = home.split('id="projects"')
    assert site["pipelines"]
    for flow in site["pipelines"]:
        assert f'class="flow kind-{flow["kind"].lower().replace(" ", "-")}"' in hero, flow["kind"]
    assert "projects/" not in hero.split("data-flows")[1]
    # Featured projects lead the list, in the order their front matter gives, with pictures.
    featured = ["realtime-events", "warehouse", "coffee-chat-nlp", "review-search"]
    positions = [projects.index(f"projects/{slug}/") for slug in featured]
    assert positions == sorted(positions)
    more = projects.index("More projects")
    assert positions[-1] < more < projects.index("projects/sheet-automation/")
    for slug in featured:
        for theme in ("light", "dark"):
            assert (out / "static" / "img" / "previews" / f"{slug}-{theme}.webp").is_file(), slug
    assert (out / "static" / "fonts" / "archivo.woff2").is_file()
    search = (out / "projects" / "review-search" / "index.html").read_text(encoding="utf-8")
    assert "data-playground" in search and "data-scenarios" in search
    sheet = (out / "projects" / "sheet-automation" / "index.html").read_text(encoding="utf-8")
    assert "data-sheet-demo" in sheet
    nlp = (out / "projects" / "coffee-chat-nlp" / "index.html").read_text(encoding="utf-8")
    assert "data-chat-demo" in nlp and "data-test-browser" in nlp and "data-confusion-table" in nlp
    assert "not a list of canned replies" in nlp
    # Every project card says it can be opened, and what the visitor will find there.
    published = len(list((out / "projects").glob("*/index.html")))
    assert projects.count("data-project-card") == projects.count('class="cta"') == published
    assert "Explore the dashboard" in home and "See the model at work" in home
    # Every project page opens with a summary and ends with somewhere to go next.
    for page in (out / "projects").glob("*/index.html"):
        html = page.read_text(encoding="utf-8")
        assert "At a glance" in html and "Next project" in html, page.parent.name
    scripts = (
        "review-search.js",
        "review-search-data.js",
        "scenarios.js",
        "sheet-automation.js",
        "coffee-chat.js",
        "coffee-chat-data.js",
    )
    for script in scripts:
        assert (out / "static" / "js" / "explainers" / script).is_file(), script


def test_internal_links_and_anchors_resolve(build, content_dir):
    (content_dir / "projects" / "demo.md").write_text(PUBLISHED_PROJECT, encoding="utf-8")
    out = build(content_dir)

    for page in out.rglob("*.html"):
        for link in parse(page).links:
            if not link.startswith((BASE_PATH, "#")):
                assert not link.startswith("/"), f"{page.name}: {link} ignores the base path"
                continue
            path, _, fragment = link.partition("#")
            target = url_path_to_file(out, path) if path else page
            assert target.is_file(), f"{page.relative_to(out)}: broken link {link}"
            if fragment and target.suffix == ".html":
                assert fragment in parse(target).ids, f"{page.relative_to(out)}: no #{fragment}"


def test_published_project_gets_page_card_and_sitemap_entry(build, content_dir):
    (content_dir / "projects" / "demo.md").write_text(PUBLISHED_PROJECT, encoding="utf-8")
    out = build(content_dir)

    project_page = out / "projects" / "demo" / "index.html"
    assert project_page.is_file()
    assert "Demo pipeline" in project_page.read_text(encoding="utf-8")
    assert f'href="{BASE_PATH}projects/demo/"' in (out / "index.html").read_text(encoding="utf-8")
    assert f"{BASE_URL}projects/demo/" in (out / "sitemap.xml").read_text(encoding="utf-8")


def test_project_with_missing_fields_fails_the_build(build, content_dir):
    (content_dir / "projects" / "broken.md").write_text("title: Broken\n\nBody\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"broken\.md: missing front matter fields: kind, summary"):
        build(content_dir)


def test_project_without_its_preview_picture_fails_the_build(build, content_dir):
    project = PUBLISHED_PROJECT.replace("date:", "preview_alt: A picture\ndate:")
    (content_dir / "projects" / "demo.md").write_text(project, encoding="utf-8")

    with pytest.raises(ValueError, match=r"demo\.md: 'preview_alt' needs"):
        build(content_dir)


def test_emphasis_in_site_content_is_escaped(build, content_dir):
    site_file = content_dir / "site.yaml"
    site = yaml.safe_load(site_file.read_text(encoding="utf-8"))
    site["experience"][0]["highlights"] = ["**Built <b>it</b>** & shipped"]
    site_file.write_text(yaml.safe_dump(site), encoding="utf-8")

    home = (build(content_dir) / "index.html").read_text(encoding="utf-8")
    assert "<strong>Built &lt;b&gt;it&lt;/b&gt;</strong> &amp; shipped" in home


def test_cv_button_appears_only_with_a_link(build, content_dir):
    site_file = content_dir / "site.yaml"
    site = yaml.safe_load(site_file.read_text(encoding="utf-8"))
    site["contact"].pop("cv", None)
    site_file.write_text(yaml.safe_dump(site), encoding="utf-8")
    assert "Download CV" not in (build(content_dir) / "index.html").read_text(encoding="utf-8")

    site["contact"]["cv"] = "https://example.com/cv"
    site_file.write_text(yaml.safe_dump(site), encoding="utf-8")
    home = (build(content_dir) / "index.html").read_text(encoding="utf-8")
    assert home.count('href="https://example.com/cv"') == home.count("Download CV") == 2

    site["contact"]["cv"] = "cv.pdf"
    site_file.write_text(yaml.safe_dump(site), encoding="utf-8")
    with pytest.raises(ValueError, match="must be a link"):
        build(content_dir)


def test_shared_links_show_a_picture(build):
    out = build(PROJECT_ROOT / "content")

    assert (out / "static" / "img" / "share.png").is_file()
    tag = f'<meta property="og:image" content="{BASE_URL}static/img/share.png">'
    for page in out.rglob("*.html"):
        assert tag in page.read_text(encoding="utf-8"), page.relative_to(out)


def test_site_yaml_missing_section_fails_the_build(build, content_dir):
    site_file = content_dir / "site.yaml"
    site = yaml.safe_load(site_file.read_text(encoding="utf-8"))
    del site["experience"]
    site_file.write_text(yaml.safe_dump(site), encoding="utf-8")

    with pytest.raises(ValueError, match="missing required keys: experience"):
        build(content_dir)


def test_no_phone_number_is_published(build):
    out = build(PROJECT_ROOT / "content")
    phone = re.compile(r"(\+62|\b0)8\d{7,}")

    for file in out.rglob("*"):
        if file.suffix in (".html", ".xml", ".txt", ".json"):
            assert not phone.search(file.read_text(encoding="utf-8")), file.name


class ScriptAudit(HTMLParser):
    """Collects what the Content-Security-Policy has to allow on a page."""

    def __init__(self):
        super().__init__()
        self.csp: str | None = None
        self.inline_scripts = 0
        self.inline_styles: list[str] = []
        self.event_handlers: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("http-equiv") == "Content-Security-Policy":
            self.csp = attrs.get("content")
        if tag == "script" and not attrs.get("src"):
            self.inline_scripts += 1
        if tag == "style":
            self.inline_styles.append("<style>")
        if "style" in attrs:
            self.inline_styles.append(f"<{tag} style=...>")
        self.event_handlers += [f"<{tag} {name}=...>" for name in attrs if name.startswith("on")]


def test_every_page_has_a_strict_content_security_policy(build):
    """Pages carry a CSP that refuses inline code, and nothing on them needs it."""
    out = build(PROJECT_ROOT / "content")

    pages = list(out.rglob("*.html"))
    assert pages
    for page in pages:
        audit = ScriptAudit()
        audit.feed(page.read_text(encoding="utf-8"))
        name = page.relative_to(out)
        assert audit.csp, f"{name}: no Content-Security-Policy"
        assert "script-src 'self'" in audit.csp and "'unsafe-inline'" not in audit.csp, name
        assert "object-src 'none'" in audit.csp, name
        assert audit.inline_scripts == 0, f"{name}: inline <script> would be blocked"
        assert not audit.inline_styles, f"{name}: {audit.inline_styles} would be blocked"
        assert not audit.event_handlers, f"{name}: {audit.event_handlers} would be blocked"
