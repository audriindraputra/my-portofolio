"""Build the data pipelines, then freeze the Flask site into static files in build/.

uv run python freeze.py           # build only
uv run python freeze.py --serve   # build, then preview it at the production path
"""

import argparse
import warnings

from flask_frozen import MissingURLGeneratorWarning

from app import create_app
from pipelines.build import run_all

# Expected while every project is still a draft; any other endpoint still warns.
warnings.filterwarnings(
    "ignore", r"Nothing frozen for endpoints site\.project\.", MissingURLGeneratorWarning
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--serve", action="store_true", help="serve the build on http://localhost:8000"
    )
    args = parser.parse_args()

    for pipeline, counts in run_all().items():
        print(f"Pipeline {pipeline}:", ", ".join(f"{n:,} {name}" for name, n in counts.items()))

    app = create_app()
    freezer = app.extensions["freezer"]
    if args.serve:
        freezer.run(port=8000)
    else:
        urls = freezer.freeze()
        print(f"Built {len(urls)} files into {app.config['FREEZER_DESTINATION']}")


if __name__ == "__main__":
    main()
