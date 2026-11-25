"""Build the simplified Indonesia basemap used by the dashboard (run once, output committed).

Source: Natural Earth 1:50m Admin 0 countries (public domain), e.g.
https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson

    uv run python -m pipelines.market_coverage.basemap path/to/ne_50m_admin_0_countries.geojson
"""

import json
import sys
from pathlib import Path

from . import PACKAGE_DIR
from .reference import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, MAP_HEIGHT, MAP_WIDTH, project

BASEMAP_FILE = PACKAGE_DIR / "basemap.json"
NEIGHBOURS = {"MYS", "BRN", "SGP", "TLS", "PNG", "PHL", "AUS"}
TOLERANCE_DEG = 0.03  # ~3 km: invisible at dashboard size, keeps the file small
MIN_AREA_DEG2 = 0.004  # drop specks smaller than ~50 km²


def simplify(points: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Ramer-Douglas-Peucker line simplification."""
    if len(points) < 3:
        return points
    (x1, y1), (x2, y2) = points[0], points[-1]
    dx, dy = x2 - x1, y2 - y1
    norm = (dx * dx + dy * dy) ** 0.5 or 1e-12
    index, max_dist = 0, 0.0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        dist = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / norm
        if dist > max_dist:
            index, max_dist = i, dist
    if max_dist <= tolerance:
        return [points[0], points[-1]]
    left = simplify(points[: index + 1], tolerance)
    return left[:-1] + simplify(points[index:], tolerance)


def simplify_ring(ring: list[tuple[float, float]], tolerance: float) -> list[tuple[float, float]]:
    """Simplify a closed ring. Its first and last points coincide, which would make every
    point look collinear to RDP, so each half is simplified separately."""
    mid = len(ring) // 2
    return simplify(ring[: mid + 1], tolerance)[:-1] + simplify(ring[mid:], tolerance)


def area(ring: list[tuple[float, float]]) -> float:
    edges = zip(ring, ring[1:], strict=False)
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in edges)) / 2


def in_frame(ring: list[tuple[float, float]], margin: float = 2.0) -> bool:
    return any(
        LON_MIN - margin <= lon <= LON_MAX + margin and LAT_MIN - margin <= lat <= LAT_MAX + margin
        for lon, lat in ring
    )


def to_path(rings: list[list[tuple[float, float]]]) -> str:
    parts = []
    for ring in rings:
        coords = [project(lon, lat) for lon, lat in ring]
        parts.append("M" + "L".join(f"{x:g},{y:g}" for x, y in coords) + "Z")
    return "".join(parts)


def outer_rings(geometry: dict) -> list[list[tuple[float, float]]]:
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    return [[tuple(point) for point in polygon[0]] for polygon in polygons]


def build(source: Path) -> dict:
    features = json.loads(source.read_text(encoding="utf-8"))["features"]
    land = {"indonesia": [], "neighbours": []}
    for feature in features:
        code = feature["properties"]["ADM0_A3"]
        if code != "IDN" and code not in NEIGHBOURS:
            continue
        for ring in outer_rings(feature["geometry"]):
            if not in_frame(ring) or area(ring) < MIN_AREA_DEG2:
                continue
            ring = simplify_ring(ring, TOLERANCE_DEG)
            if len(ring) >= 4:
                land["indonesia" if code == "IDN" else "neighbours"].append(ring)
    return {
        "width": MAP_WIDTH,
        "height": MAP_HEIGHT,
        "indonesia": to_path(land["indonesia"]),
        "neighbours": to_path(land["neighbours"]),
        "attribution": "Basemap: Natural Earth (public domain)",
    }


if __name__ == "__main__":
    basemap = build(Path(sys.argv[1]))
    BASEMAP_FILE.write_text(json.dumps(basemap, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {BASEMAP_FILE} ({BASEMAP_FILE.stat().st_size / 1024:.0f} KB)")
