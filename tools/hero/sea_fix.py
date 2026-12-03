"""Buildings standing on the sea (after the district compaction a few coasts overlap the water tiles):
every OSM building with > 30 % of its footprint on water is added to <layout>'s "originals" (strip_chunks then cuts it
whole, district_place clears its balconies / ACs) and "sea": true makes strip_chunks cut roads / pavements on water.
usage: sea_fix.py <hero dir name>   (run before strip_chunks.py)"""
import json, sys
from pathlib import Path
import shapely
from shapely.geometry import Polygon
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/map")); import common as C
SEA = shapely.from_wkb((ROOT / "build/hero/sea_water.wkb").read_bytes()); shapely.prepare(SEA)
w = json.loads((ROOT / "build/unreal/world.json").read_text()); DL = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())
D, seeds = DL["delta"], DL["seeds"]; ox, oz = w["origin"]["east"], w["origin"]["south"]; g = C.Grid(C.load_config())
def dist_raw(e, s): return min(seeds, key=lambda k: (e - seeds[k][0]) ** 2 + (s - seeds[k][1]) ** 2)
out, seen = [], set()
for f in ("karachi-saddar", "karachi-clifton", "karachi-mazar", "karachi-airport", "karachi-seaview"):
    for el in json.loads((ROOT / f"data/osm/{f}.json").read_text())["elements"]:
        t = el.get("tags", {})
        if el["type"] != "way" or "geometry" not in el or "building" not in t or el["id"] in seen or len(el["geometry"]) < 4:
            continue
        seen.add(el["id"])
        pts = []
        for p in el["geometry"]:
            e, n = g.en(p["lon"], p["lat"]); pts.append((e - ox, -n - oz))
        c = Polygon(pts).centroid; k = dist_raw(c.x, c.y)
        poly = Polygon([(x + D[k][0], y + D[k][1]) for x, y in pts]).buffer(0)
        if poly.area < 10 or not poly.intersects(SEA):
            continue
        if poly.intersection(SEA).area / poly.area > .3:
            out.append([[round(x, 2), round(y, 2)] for x, y in poly.exterior.coords])
lp = ROOT / "build/hero" / sys.argv[1] / "layout.json"; L = json.loads(lp.read_text())
L["originals"] = [o for o in L.get("originals", []) if not o in L.get("sea_originals", [])] + out
L["sea_originals"] = out; L["sea"] = True
lp.write_text(json.dumps(L))
print(len(out), "buildings on the water ->", lp)
