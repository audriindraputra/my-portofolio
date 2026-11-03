import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml

from app import PROJECT_ROOT

from .conftest import BASE_PATH, BASE_URL

PUBLISHED_PROJECT = """\
title: Demo pipeline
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
            if name in ("href", "src") and value:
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
    assert not (out / "projects").exists()
    assert "Example case study" not in (out / "index.html").read_text(encoding="utf-8")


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

    with pytest.raises(ValueError, match=r"broken\.md: missing front matter fields: summary"):
        build(content_dir)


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
        if file.suffix in (".html", ".xml", ".txt"):
            assert not phone.search(file.read_text(encoding="utf-8")), file.name
