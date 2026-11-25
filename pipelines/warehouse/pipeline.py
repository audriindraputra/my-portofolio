from pathlib import Path

from . import DATA_DIR, OUTPUT_FILE
from .export import export
from .generate import generate
from .transform import transform


def run(raw_dir: Path = DATA_DIR / "raw", output: Path = OUTPUT_FILE) -> dict[str, int]:
    """Generate raw extracts, build the marts and write the dashboard JSON."""
    counts = generate(raw_dir)
    con = transform(raw_dir)
    try:
        export(con, output)
    finally:
        con.close()
    return counts
