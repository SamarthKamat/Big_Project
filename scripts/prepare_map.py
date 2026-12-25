"""One-off: cut California out of the US Census county map and draw it as a small set of lines.

    npm pack us-atlas@3.0.1        (public-domain Census outlines, packed for the web)
    python scripts/prepare_map.py  path/to/counties-10m.json

The result, data/california-map.json, is already in the repository.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIDDLE_LATITUDE = math.radians(37.2)  # keeps California's proportions right
WEST, NORTH, SCALE = -124.6, 42.1, 100  # map units per degree of latitude


def to_map(longitude: float, latitude: float) -> tuple:
    """Turn a place on Earth into a point on our flat map."""
    x = (longitude - WEST) * math.cos(MIDDLE_LATITUDE) * SCALE
    y = (NORTH - latitude) * SCALE
    return round(x, 2), round(y, 2)


def main(source: str) -> None:
    atlas = json.loads(Path(source).read_text("utf-8"))
    scale, shift = atlas["transform"]["scale"], atlas["transform"]["translate"]

    def unpack(arc):
        x = y = 0
        for dx, dy in arc:
            x, y = x + dx, y + dy
            yield to_map(x * scale[0] + shift[0], y * scale[1] + shift[1])

    counties = [g for g in atlas["objects"]["counties"]["geometries"] if str(g["id"]).startswith("06")]
    times_used, land = {}, []
    for county in counties:
        shapes = county["arcs"] if county["type"] == "MultiPolygon" else [county["arcs"]]
        for shape in shapes:
            for ring in shape:
                points = []
                for index in ring:
                    number = index if index >= 0 else ~index
                    times_used[number] = times_used.get(number, 0) + 1
                    piece = list(unpack(atlas["arcs"][number]))
                    piece = piece if index >= 0 else piece[::-1]
                    points += piece[1:] if points else piece
                land.append(points)

    def line(points, close=False):
        return "M" + "L".join(f"{x:g} {y:g}" for x, y in points) + ("Z" if close else "")

    # A line used by two counties is a border between them; a line used once is the state's edge.
    borders = [line(unpack(atlas["arcs"][n])) for n, used in times_used.items() if used > 1]
    edge = [line(unpack(atlas["arcs"][n])) for n, used in times_used.items() if used == 1]
    xs = [x for ring in land for x, _ in ring]
    ys = [y for ring in land for _, y in ring]
    drawing = {
        "source": "US Census Bureau county outlines (public domain), via the us-atlas package",
        "size": [math.ceil(max(xs)) + 6, math.ceil(max(ys)) + 6],
        "land": "".join(line(ring, close=True) for ring in land),
        "borders": "".join(borders),
        "edge": "".join(edge),
    }
    target = ROOT / "data" / "california-map.json"
    target.write_text(json.dumps(drawing), encoding="utf-8")
    print(f"{target.name}: {len(counties)} counties, {target.stat().st_size // 1024} KB, size {drawing['size']}")


if __name__ == "__main__":
    main(sys.argv[1])
