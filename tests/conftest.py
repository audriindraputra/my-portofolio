import shutil
from pathlib import Path

import pytest

from app import PROJECT_ROOT, create_app

# A base URL with a sub-path, like GitHub Pages project sites, so path-prefix bugs show up.
BASE_URL = "https://example.github.io/portfolio/"
BASE_PATH = "/portfolio/"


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
