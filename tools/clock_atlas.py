"""Pack Natural Earth 1:50m GeoJSON into integer coordinates for the clock.

Pass a directory containing land, lakes, admin_0_boundary_lines_land and
populated_places_simple from natural-earth-vector/geojson (ne_50m_ prefix
optional). This build step runs offline. The app ships the resulting atlas.
"""
import json
from pathlib import Path
import sys


def features(folder, layer):
    path = folder / f"ne_50m_{layer}.geojson"
    if not path.exists():
        path = folder / f"{layer}.geojson"
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def paths(folder, layer):
    for feature in features(folder, layer):
        shape = feature["geometry"]
        geometry = shape["coordinates"]
        if shape["type"] == "LineString":
            geometry = [geometry]
        elif shape["type"] == "MultiPolygon":
            geometry = [ring for polygon in geometry for ring in polygon]
        else:
            assert shape["type"] in ("MultiLineString", "Polygon")
        for line in geometry:
            result = []
            for lon, lat in line:
                point = [round((lon+180)*12), round((90-lat)*12)]
                if result[-2:] != point:
                    result.extend(point)
            if len(result) >= (4 if "Line" in shape["type"] else 8):
                yield result


def build(folder):
    cities = []
    for entry in features(folder, "populated_places_simple"):
        props = entry["properties"]
        lon, lat = entry["geometry"]["coordinates"]
        cities.append([round(lon, 2), round(lat, 2), props["pop_max"],
                       props["nameascii"] if props["scalerank"] <= 3 else ""])
    atlas = dict(land=list(paths(folder, "land")), water=list(paths(folder, "lakes")),
                 borders=list(paths(folder, "admin_0_boundary_lines_land")),
                 cities=sorted(cities, key=lambda item: -item[2]))
    target = Path(__file__).resolve().parents[1] / "vapor98se/widgets/clock_atlas.json"
    target.write_text(json.dumps(atlas, separators=(",", ":")) + "\n", encoding="ascii")


if __name__ == "__main__":
    build(Path(sys.argv[1]))
