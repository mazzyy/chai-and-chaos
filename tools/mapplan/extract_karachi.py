"""Karachi as it is in the game world (world.json metres: east, south) for the Mini Pakistan planning map:
built chunks per district (+ a suggested trim so the whole world stays under 100 km²), landmarks, and every OSM
flyover / bridge / underpass that falls on built land. -> build/mapplan/karachi.json"""
import json, sys, collections, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/map")); import common as C
from shapely.geometry import LineString, Point, box
from shapely.ops import unary_union
w = json.loads((ROOT / "build/unreal/world.json").read_text()); DL = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())
D, seeds = DL["delta"], DL["seeds"]; ox, oz = w["origin"]["east"], w["origin"]["south"]; g = C.Grid(C.load_config())
def dist_raw(e, s): return min(seeds, key=lambda k: (e - seeds[k][0]) ** 2 + (s - seeds[k][1]) ** 2)
def world(lon, lat):
    e, n = g.en(lon, lat); e, s = e - ox, -n - oz; k = dist_raw(e, s); return (e + D[k][0], s + D[k][1]), k
def dist_new(e, s): return min(seeds, key=lambda k: (e - seeds[k][0] - D[k][0]) ** 2 + (s - seeds[k][1] - D[k][1]) ** 2)
CS = 400
chunks = [dict(e=c["east"], s=c["south"], d=dist_new(c["east"] + 200, c["south"] + 200)) for c in w["chunks"]]
land = unary_union([box(c["e"], c["s"], c["e"] + CS, c["s"] + CS) for c in chunks])
# landmarks (OSM names / known places), positioned like the game does
LM = [("Mazar-e-Quaid", 67.0410, 24.8754, "landmark"), ("Empress Market", 67.029518, 24.862528, "landmark"), ("Burns Road", 67.0210, 24.8570, "hero"),
      ("Frere Hall", 67.0333, 24.8478, "landmark"), ("Teen Talwar", 67.033656, 24.833856, "landmark"), ("Do Talwar", 67.03386, 24.82121, "landmark"),
      ("Bahria Icon Tower", 67.0294, 24.8146, "tower"), ("Abdullah Shah Ghazi shrine", 67.0300, 24.8130, "landmark"), ("Dolmen Mall Clifton", 67.0400, 24.8000, "hero"),
      ("DHA 27th Street", 67.0375, 24.8060, "hero"), ("Sea View beach", 67.0560, 24.7900, "landmark"), ("Jinnah International Airport", 67.1570, 24.9008, "landmark"),
      ("Mohatta Palace", 67.0302, 24.8114, "landmark")]
lms = []
for name, lon, lat, kind in LM:
    (e, s), k = world(lon, lat); lms.append(dict(name=name, e=round(e), s=round(s), kind=kind, on=land.buffer(150).contains(Point(e, s))))
tw = json.loads((ROOT / "build/hero/towers/layout.json").read_text())["towers"]
for t in tw: lms.append(dict(name={"TW_Icon": "Bahria Icon (model)", "TW_Emaar": "Emaar towers", "TW_Parsa": "Parsa tower"}[t["mesh"]], e=round(t["e"]), s=round(t["s"]), kind="tower", on=True))
lms = [l for l in lms if l["name"] != "Bahria Icon Tower"]
# trim suggestion: drop the built chunks farthest from anything we care about until Karachi is ~TARGET km²
TARGET = 46.0
anchors = [Point(l["e"], l["s"]) for l in lms if l["on"]]
for c in chunks:
    p = Point(c["e"] + 200, c["s"] + 200); c["score"] = min(p.distance(a) for a in anchors)
order = sorted(chunks, key=lambda c: -c["score"])
ncut = max(0, len(chunks) - int(TARGET * 1e6 / CS / CS))
for c in order[:ncut]: c["cut"] = 1
# flyovers, bridges, underpasses on built land
seen, structs = set(), []
for f in ("karachi-roads", "karachi-saddar", "karachi-clifton", "karachi-mazar", "karachi-airport", "karachi-seaview"):
    for el in json.loads((ROOT / f"data/osm/{f}.json").read_text())["elements"]:
        t = el.get("tags", {})
        if el["type"] != "way" or "highway" not in t or el["id"] in seen or not (t.get("bridge") or t.get("tunnel")) or "geometry" not in el:
            continue
        if t["highway"] in ("footway", "path", "steps", "service", "cycleway"):
            continue
        seen.add(el["id"])
        pts = []
        for p in el["geometry"]:
            e, n = g.en(p["lon"], p["lat"]); pts.append((e - ox, -n - oz))
        mid = pts[len(pts) // 2]; k = dist_raw(*mid)
        pts = [(x + D[k][0], y + D[k][1]) for x, y in pts]
        L = LineString(pts)
        if L.length < 25 or not land.intersects(L):
            continue
        structs.append(dict(kind="under" if t.get("tunnel") else "over", name=t.get("name:en") or t.get("name") or "", hw=t["highway"],
                            pts=[[round(x), round(y)] for x, y in L.simplify(4).coords], m=round(L.length), id=el["id"], layer=t.get("layer")))
by = collections.Counter((s["kind"], s["name"] or "(unnamed)") for s in structs)
out = dict(chunk=CS, chunks=[[c["e"], c["s"], {"saddar": "s", "mazar": "m", "clifton": "c", "airport": "a", "seaview": "e"}[c["d"]], c.get("cut", 0)] for c in chunks], landmarks=lms, structures=structs,
           frame=[min(c["e"] for c in chunks), min(c["s"] for c in chunks), max(c["e"] for c in chunks) + CS, max(c["s"] for c in chunks) + CS])
(ROOT / "build/mapplan").mkdir(parents=True, exist_ok=True)
(ROOT / "build/mapplan/karachi.json").write_text(json.dumps(out, separators=(",", ":")))
print(len(chunks), "chunks,", ncut, "suggested cut ->", (len(chunks) - ncut) * CS * CS / 1e6, "km²;", len(structs), "structures", len(json.dumps(out)) // 1024, "KB")
print([ (l["name"], l["on"]) for l in lms])
print(by.most_common(25))
