"""Build the small canton map the website draws, from the official swisstopo boundaries.

Run: uv run --with pyshp --with "shapely>=2.1" python -m src.build_map

Reads data/raw/swisstopo/swissboundaries3d_2026-01_2056_5728.shp.zip (swissBOUNDARIES3D, layer
TLM_KANTONSGEBIET, Swiss coordinates LV95; not in git, URL and hash in docs/data_sources.md) and
writes web/data/cantons_map.json: one SVG path per canton in a 1000 unit wide drawing, with a
label point and the size of the canton on the drawing.

The borders are simplified to about 500 metres as one coverage, so neighbouring cantons keep a
shared border without gaps. The file only needs a rebuild if the cantons change.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

RAW = Path("data/raw/swisstopo/swissboundaries3d_2026-01_2056_5728.shp.zip")
LAYER = "swissBOUNDARIES3D_1_5_TLM_KANTONSGEBIET"
OUT = Path("web/data/cantons_map.json")
WIDTH = 1000          # drawing units across Switzerland
TOLERANCE_M = 500     # simplification of the borders in metres
# BFS canton numbers in the order of the Federal Constitution
CANTON_BY_NUMBER = dict(enumerate(
    ["zh", "be", "lu", "ur", "sz", "ow", "nw", "gl", "zg", "fr", "so", "bs", "bl", "sh", "ar", "ai", "sg", "gr",
     "ag", "tg", "ti", "vd", "vs", "ne", "ge", "ju"], start=1))


def read_cantons() -> dict[str, object]:
    """One 2D geometry per canton (all its parts joined), keyed by the lower-case abbreviation."""
    import shapefile
    import shapely
    from shapely.geometry import shape

    with zipfile.ZipFile(RAW) as z:
        part = lambda ext: io.BytesIO(z.read(next(n for n in z.namelist() if n.endswith(f"{LAYER}.{ext}"))))
        reader = shapefile.Reader(shp=part("shp"), dbf=part("dbf"), shx=part("shx"), encoding="utf-8")
        parts: dict[str, list] = {}
        names: dict[str, str] = {}
        for sr in reader.iterShapeRecords():
            rec = sr.record.as_dict()
            key = CANTON_BY_NUMBER[int(rec["KANTONSNUM"])]
            parts.setdefault(key, []).append(shapely.force_2d(shape(sr.shape.__geo_interface__)))
            names[key] = rec["NAME"]
    if set(parts) != set(CANTON_BY_NUMBER.values()):
        raise ValueError(f"cantons missing in the boundary file: {sorted(set(CANTON_BY_NUMBER.values()) - set(parts))}")
    print("names in the file:", ", ".join(f"{k}={names[k]}" for k in CANTON_BY_NUMBER.values()))
    return {k: shapely.unary_union(v) for k, v in parts.items()}


def build() -> dict:
    import shapely

    cantons = read_cantons()
    keys = list(cantons)
    simple = dict(zip(keys, shapely.coverage_simplify([cantons[k] for k in keys], TOLERANCE_M)))
    minx, miny, maxx, maxy = shapely.unary_union(list(simple.values())).bounds
    scale = WIDTH / (maxx - minx)
    height = round((maxy - miny) * scale)
    px = lambda x, y: (round((x - minx) * scale, 1), round((maxy - y) * scale, 1))   # north is up

    def path(geom) -> str:
        polygons = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        out = []
        for poly in polygons:
            for ring in [poly.exterior, *poly.interiors]:
                pts = [px(x, y) for x, y in ring.coords[:-1]]
                out.append("M" + "L".join(f"{x:g},{y:g}" for x, y in pts) + "Z")
        return "".join(out)

    out = {}
    for k in keys:
        g = simple[k]
        point = g.representative_point()
        x, y = px(point.x, point.y)
        bx0, by0, bx1, by1 = g.bounds
        out[k] = {"d": path(g), "x": x, "y": y, "size": round(min(bx1 - bx0, by1 - by0) * scale, 1)}
    return {"source": "swissBOUNDARIES3D 2026-01, Federal Office of Topography swisstopo",
            "tolerance_m": TOLERANCE_M, "width": WIDTH, "height": height, "cantons": out}


def main() -> None:
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {OUT}: {len(data['cantons'])} cantons, {data['width']} x {data['height']}, {OUT.stat().st_size // 1024} kB")
    print("smallest on the drawing:", sorted((v["size"], k) for k, v in data["cantons"].items())[:6])


if __name__ == "__main__":
    main()
