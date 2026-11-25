"""uv run python -m pipelines.market_coverage"""

from . import DATA_DIR, OUTPUT_FILE
from .pipeline import run

counts = run()
print(", ".join(f"{n:,} {name}" for name, n in counts.items()), f"-> {DATA_DIR / 'raw'}")
print(f"Dashboard data -> {OUTPUT_FILE} ({OUTPUT_FILE.stat().st_size / 1024:.0f} KB)")
