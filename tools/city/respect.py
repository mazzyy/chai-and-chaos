"""Places of worship from the OSM data, as footprints in world.json metres (east, south). Mosques, churches, temples and
shrines never get the generic city facades (no shops, posters, grime or laundry on them: owner's rule in product.md)."""
import json
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "map"))
import common as C  # noqa: E402

REL = {"mosque", "church", "temple", "shrine", "religious", "cathedral", "chapel", "synagogue", "gurdwara", "mandir", "mausoleum", "tomb"}


def is_worship(t):
    return (t.get("building") in REL or t.get("amenity") == "place_of_worship" or t.get("religion") is not None
            or t.get("historic") in ("tomb", "shrine", "mausoleum", "memorial") or "masjid" in t.get("name", "").lower()
            or "mosque" in t.get("name", "").lower() or "mazar" in t.get("name", "").lower() or "dargah" in t.get("name", "").lower())


def footprints(world):
    cfg = C.load_config()
    g = C.Grid(cfg)
    cs = g.chunk
    off = {(c["x"], c["z"]): (c["east"] - c["x"] * cs, c["south"] - c["z"] * cs) for c in world["chunks"]}
    out = []
    for f in sorted((ROOT / "data" / "osm").glob("karachi-*.json")):
        for el in json.loads(f.read_text()).get("elements", []):
            t = el.get("tags", {})
            if not is_worship(t):
                continue
            geom = el.get("geometry") or [p for m in el.get("members", []) if m.get("role") == "outer" for p in m.get("geometry", [])]
            pts = [(p["lon"], p["lat"]) for p in geom if p]
            if len(pts) < 4:
                continue
            lon, lat = np.array(pts).T
            e, n = g.en(lon, lat)
            k = g.chunk_of(float(e.mean()), float(n.mean()))
            if k not in off:
                continue
            oe, os_ = off[k]
            P = Polygon(np.column_stack([e + oe, -n + os_])).buffer(0)
            if P.area > 4:
                out.append((t.get("name", ""), P))
    return out
