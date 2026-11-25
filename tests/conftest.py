import shutil
from pathlib import Path

import pytest

from app import PROJECT_ROOT, create_app
from pipelines.build import run_all

# A base URL with a sub-path, like GitHub Pages project sites, so path-prefix bugs show up.
BASE_URL = "https://example.github.io/portfolio/"
BASE_PATH = "/portfolio/"


@pytest.fixture(scope="session", autouse=True)
def dashboard_data():
    """The site build needs the pipelines' JSON, exactly as freeze.py produces it."""
    run_all()


@pytest.fixture
def content_dir(tmp_path: Path) -> Path:
    """A throwaway copy of the real content that a test may modify."""
    target = tmp_path / "content"
    shutil.copytree(PROJECT_ROOT / "content", target)
    return target


@pytest.fixture
def build(tmp_path: Path):
    """Freeze the site from a content directory and return the output directory."""

    def _build(content: Path) -> Path:
        destination = tmp_path / "build"
        app = create_app(
            {
                "CONTENT_DIR": content,
                "FREEZER_DESTINATION": destination,
                "FREEZER_BASE_URL": BASE_URL,
            }
        )
        app.extensions["freezer"].freeze()
        return destination

    return _build
