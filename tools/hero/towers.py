"""Where the user's towers stand -> build/hero/towers/layout.json (same format strip_chunks.py reads)."""
import sys, json, math
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "tools/map"), str(ROOT / "tools/unreal")]
import common as C, export_for_unreal as e
from shapely.geometry import Polygon, LineString, box
from shapely import affinity
from shapely.strtree import STRtree
g = C.Grid(C.load_config()); W = json.load(open(ROOT / "build/unreal/world.json")); D = json.load(open(ROOT / "build/unreal/world.json.deltas.json"))["delta"]; ox, oz = W["origin"]["east"], W["origin"]["south"]
def osm(reg, dk):
    B, R = [], []
    for el in json.load(open(ROOT / f"data/osm/karachi-{reg}.json"))["elements"]:
        t = el.get("tags", {})
        if el["type"] != "way" or "geometry" not in el or len(el["geometry"]) < 2: continue
        q = [(lambda E, n: (E - ox + D[dk][0], -n - oz + D[dk][1]))(*g.en(a["lon"], a["lat"])) for a in el["geometry"]]
        if "building" in t and len(q) > 3: B.append((Polygon(q).buffer(0), t))
        elif t.get("highway") in ("primary", "secondary", "tertiary", "trunk", "residential"): R.append((LineString(q).buffer(5), t))
    return B, R
def verts(n):
    j, b = e.read_glb(ROOT / f"build/hero/towers/{n}.glb"); return np.concatenate([e.accessor(j, b, p["attributes"]["POSITION"]) for p in j["meshes"][0]["primitives"]])
out, clear, orig = [], [], []
def put(n, e0, s0, yaw, reg, dk, anchor=None):
    P = verts(n); x, z = P[:, 0], P[:, 2]; th = math.radians(yaw)                    # glTF x east, z south = Unreal X, Y
    if anchor:
        h = P[:, 1]; H = h.max(); m = (h > .7 * H) & (h < .85 * H); ax, az = (x[m].min() + x[m].max()) / 2, (z[m].min() + z[m].max()) / 2
        lo = (h > .5 * H) & (h < .6 * H); print(n, "icon axis", round(ax, 1), round(az, 1), "spread at 50-60%:", [round(float(v)) for v in (x[lo].min(), x[lo].max(), z[lo].min(), z[lo].max())])
        e0, s0 = e0 - (ax * math.cos(th) - az * math.sin(th)), s0 - (ax * math.sin(th) + az * math.cos(th))
    foot = affinity.translate(affinity.rotate(box(x.min(), z.min(), x.max(), z.max()), yaw, origin=(0, 0)), e0, s0); B, R = osm(reg, dk)
    bad = [(round(r.intersection(foot).area), t.get("highway"), t.get("name")) for r, t in R if r.intersects(foot)]; hit = [(b, t) for b, t in B if b.intersects(foot.buffer(-3)) and t.get("building") != "mosque"]
    print(n, "at", round(e0, 1), round(s0, 1), "yaw", yaw, "roads under plinth:", bad, "buildings replaced:", [(t.get("name"), round(b.area)) for b, t in hit])
    # the model's garden slab must not cover real roads: drop its low triangles there (made degenerate in place)
    if bad:
        import shapely
        from shapely.ops import unary_union
        RU = unary_union([r.buffer(2) for r, t in R if r.intersects(foot)]); f = ROOT / f"build/hero/towers/{n}.glb"; raw = bytearray(f.read_bytes()); j, b = e.read_glb(f); off = len(raw) - len(b); k_ = 0
        for p in j["meshes"][0]["primitives"]:
            a_ = j["accessors"][p["indices"]]; v_ = j["bufferViews"][a_["bufferView"]]; o_ = off + v_.get("byteOffset", 0) + a_.get("byteOffset", 0); dt = {5123: np.uint16, 5125: np.uint32}[a_["componentType"]]
            I = np.frombuffer(bytes(raw[o_:o_ + a_["count"] * dt().itemsize]), dt).reshape(-1, 3).copy(); Q = e.accessor(j, b, p["attributes"]["POSITION"]); c_ = Q[I].mean(1)
            X, Y = e0 + c_[:, 0] * math.cos(th) - c_[:, 2] * math.sin(th), s0 + c_[:, 0] * math.sin(th) + c_[:, 2] * math.cos(th); kill = shapely.contains_xy(RU, X, Y) & (c_[:, 1] < 14); I[kill] = 0; k_ += int(kill.sum()); raw[o_:o_ + I.size * dt().itemsize] = I.tobytes()
        f.write_bytes(raw); print("  slab triangles removed over roads:", k_)
    out.append(dict(mesh=n, e=e0, s=s0, yaw=yaw)); clear.append([list(p) for p in foot.exterior.coords]); orig.extend([[list(p) for p in b.exterior.coords] for b, _ in hit])
put("TW_Icon", -2057.2, 2643.8, -45.9, "clifton", "clifton", True)
put("TW_Emaar", -1010, 7200, 60, "seaview", "seaview")
# Emaar: on land near the sea (this map has water where Crescent Bay was reclaimed)
put("TW_Parsa", -2524.2, -2611.9, 60, "saddar", "saddar")
(ROOT / "build/hero/towers/layout.json").write_text(json.dumps(dict(origin=[0, 0], meshes=[], clear=clear, corridor=[], originals=orig, towers=out, lots=[], extras=[]), default=float))
