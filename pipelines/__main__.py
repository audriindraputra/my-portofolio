"""uv run python -m pipelines   (build every dashboard's data)"""

from .build import run_all

for pipeline, counts in run_all().items():
    print(f"{pipeline}:", ", ".join(f"{n:,} {name}" for name, n in counts.items()))
