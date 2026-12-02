"""Clifton roundabout monuments: Teen Talwar (three marble swords joined by arches, Khayaban-e-Iqbal) and Do Talwar
(two marble blades on a stepped pink marble plinth, the '2 Talwar' roundabout). Public monuments, modelled from photos.
Output: build/hero/teen_talwar/ and build/hero/do_talwar/ (*.glb + layout.json each)."""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
import landmark_kit as LK  # noqa: E402
from kit import lin  # noqa: E402

MARBLE = lin(244, 240, 232)
PINK = lin(226, 190, 180)
INLAY = lin(150, 146, 138)


def island(m, r, flowers=True):
    LK.ring_kerb(m, (0, 0), r, .02, .28)
    LK.disc(m, "lawn", (0, 0), r - .3, .26, lin(104, 128, 60), .8)
    if flowers:                                              # a ring of low clipped hedge inside the kerb
        LK.arc_band(m, "conoc", (0, 0), r - 1.6, r - .8, 0, 2 * math.pi, .26, .85, lin(160, 190, 140), .8, k=64)


ROW = [np.array([1.0, 0.0])]


def profile(half_base, half_top, y_flare, y_top, arch=None, top_left=None):
    """outline of a flared foot (concave curve) rising into a straight shaft; optional arch hole (half width, spring height)"""
    from shapely.geometry import Polygon, Point, box
    from shapely.ops import unary_union
    right = LK.flared(half_top, half_base, y_flare)
    left = [(-u, y) for u, y in right]
    tl = y_top if top_left is None else top_left
    outline = right + [(half_top, y_top), (-half_top, tl)] + left[::-1]
    poly = Polygon(outline).buffer(0)
    if arch:
        hw, spring = arch
        hole = unary_union([box(-hw, -1, hw, spring), Point(0, spring).buffer(hw, 24)])
        poly = poly.difference(hole)
    return poly


def stadium_island(m, half_len, r, d):
    """oval (stadium) traffic island: yellow / black kerb, grass, a hedge line and round bushes"""
    d = np.asarray(d, float) / np.linalg.norm(d); n = np.array([-d[1], d[0]])
    pts = []
    for sgn in (1, -1):
        c = d * sgn * half_len
        for k in range(25):
            t = -math.pi / 2 + math.pi * k / 24
            v = d * sgn * math.cos(t) + n * sgn * math.sin(t)
            pts.append(c + v * r)
    from shapely.geometry import Polygon
    poly = Polygon(pts).buffer(0)
    ring = list(poly.exterior.coords)
    for i, (a, b) in enumerate(zip(ring[:-1], ring[1:])):
        col = lin(232, 190, 40) if (i // 2) % 2 else lin(28, 28, 28)
        f = K.Frame(m, a, b, (np.array(b) - np.array(a))[::-1] * [1, -1] / (np.linalg.norm(np.array(b) - np.array(a)) + 1e-9), 0)
        f.box("paint", 0, f.L, .02, .3, -.3, 0, col, .5)
    import mapbox_earcut as earcut
    inner = poly.buffer(-.3)
    V = np.array(inner.exterior.coords[:-1], np.float32)
    for t in earcut.triangulate_float32(V, np.array([len(V)], np.uint32)).reshape(-1, 3):
        m.tri("lawn", [np.array([V[k][0], .28, V[k][1]]) for k in t], np.array([0, 1.0, 0]), [(V[k][0], V[k][1]) for k in t], lin(100, 126, 58), .8, 0)
    return poly


def teen_talwar(row_dir):
    """after the owner's reference sheet: one long marble base (about 19.6 x 5.5 x 6 m) whose ends flare out towards the
    top, two arched tunnels front-to-back between the swords; three square swords rising out of the base through smooth
    concave flares, tapering to symmetric pyramid points (~23 m); oval island with yellow / black kerb and round bushes"""
    m = K.Mesh()
    d = np.asarray(row_dir, float) / np.linalg.norm(row_dir)
    ROW[0] = d
    nrm = np.array([-d[1], d[0]])
    stadium_island(m, 9.0, 7.5, d)
    from shapely.geometry import Polygon, Point, box
    from shapely.ops import unary_union
    HB, DEP, S = 6.0, 5.6, 5.9                                   # base height, depth, sword spacing
    right = [(8.0 + 1.8 * (y / HB) ** 2.2, y) for y in np.linspace(0, HB, 12)]
    outline = right + [(-u, y) for u, y in right[::-1]]
    base = Polygon(outline).buffer(0)
    arches = unary_union([unary_union([box(c - 1.75, -1, c + 1.75, 2.9), Point(c, 2.9).buffer(1.75, 28)]) for c in (-S / 2, S / 2)])
    base = base.difference(arches)
    LK.extrude_profile(m, "cmarble", base, (0.0, 0.0), d, DEP, MARBLE, .85)
    for i in (-1, 0, 1):
        c = d * i * S
        secs = []
        for j in range(15):                                      # concave flare out of the base top into the shaft
            t = j / 14
            f_ = (1 - t) ** 3.0
            wu = 2.1 + (5.4 - 2.1) * f_
            ww = 2.1 + (DEP - .1 - 2.1) * f_
            secs.append(LK.rect_ring(c, d, wu, ww, HB + 4.2 * t, d))
        for j in range(1, 9):                                    # long, slim tapering square shaft
            t = j / 8
            w_ = 2.1 + (1.5 - 2.1) * t
            secs.append(LK.rect_ring(c, d, w_, w_, HB + 4.2 + 10.8 * t, d))
        apex = np.array([c[0], HB + 4.2 + 10.8 + 2.8, c[1]])
        secs.append([apex + (q - sum(secs[-1]) / 4) * .02 for q in secs[-1]])   # symmetric pyramid point
        LK.loft(m, "cmarble", secs, MARBLE, .85, cap_top=True)
    for k_, sgn in enumerate((1, -1)):                           # round bushes along the island
        for u in np.arange(-12, 12.1, 3.0):
            p = d * u + nrm * sgn * 5.6
            LK.arc_band(m, "conoc", (p[0], p[1]), 0, .55, 0, 2 * math.pi, .28, 1.0, lin(170, 200, 150), .8, k=10)
    for k in range(6):                                           # ground spotlights
        p = d * (-7.5 + 3 * k) + nrm * 4.0
        f = K.Frame(m, p - d * .15, p + d * .15, nrm, 0)
        f.box("metal", 0, .3, .28, .52, -.15, .15, lin(40, 40, 40), .7, back=True)
        f.box("glow", .05, .25, .52, .53, -.1, .1, lin(255, 245, 225), 1, back=True)
    return m, 16.5


def do_talwar(row_dir):
    """after the owner's reference sheet: two mirror-image marble blades in one plane with a narrow slit between them.
    Inner edges straight; outer edges drop straight, then sweep out in a deep concave curve into long low wings whose
    tips kick up. Left blade shorter, slanted tops. A thin ledge, then a two-step pink granite plinth (~24 m, ~2.6 m)."""
    from shapely.geometry import Polygon
    m = K.Mesh()
    d = np.asarray(row_dir, float) / np.linalg.norm(row_dir)
    ROW[0] = d
    nrm = np.array([-d[1], d[0]])
    island(m, 24.0)
    for (w, t, y0, y1) in ((24.4, 7.0, .26, 1.9), (23.4, 6.0, 1.9, 2.5)):           # cream marble plinth + cap (as the reference)
        f = K.Frame(m, -d * w / 2 + nrm * t / 2, d * w / 2 + nrm * t / 2, nrm, 0)
        f.box("cmarble", 0, w, y0, y1, -t, 0, lin(236, 226, 208), .75, back=True)
    f = K.Frame(m, -d * 11.6 + nrm * 1.9, d * 11.6 + nrm * 1.9, nrm, 0)                # marble ledge the blades stand on
    f.box("cmarble", 0, 23.2, 2.5, 2.85, -3.8, 0, MARBLE, .85, back=True)
    Y0 = 2.85
    # measured from the owner's front-view image (22 m between wing tips, ~29 m tall): slit 0.9 m, shafts ~1.5 m,
    # gentle round sweep from 13.9 m down to flat wings 1.7 m thick whose end faces lean out a little
    for sgn, top, slant in ((1, 23.8, .6), (-1, 26.1, .7)):                            # left (seen from the front) 2.3 m shorter
        gap, wing_top, end_u, yc = .45, 1.67, 10.97, 13.9
        pts = [(gap, 0.0), (end_u - .22, 0.0), (end_u, wing_top + .2), (end_u - .55, wing_top)]
        U0, A, B = end_u - .55, end_u - .55 - 1.98, yc - wing_top                    # quarter ellipse: horizontal at the
        for j in range(23, 0, -1):                                                     # wing, vertical where it meets the shaft
            ph = (math.pi / 2) * j / 24
            pts.append((U0 - A * math.cos(ph), yc - B * math.sin(ph)))
        pts += [(1.9, top - slant), (gap, top)]                                         # near-straight outer edge, slanted top
        prof = Polygon([(u * sgn, y) for u, y in pts]).buffer(0)
        from shapely.affinity import translate as tr_
        LK.extrude_profile(m, "cmarble", tr_(prof, 0, Y0), (0.0, 0.0), d, 2.0, MARBLE, .85)
    for k in range(10):                                                                # floodlights in the grass
        u = -9 + 2 * k
        for sg in (1, -1):
            p = d * u + nrm * sg * 5.4
            f = K.Frame(m, p - d * .2, p + d * .2, nrm * sg, 0)
            f.box("metal", 0, .4, .26, .55, -.2, .15, lin(30, 30, 32), .7, back=True)
            f.box("glow", .05, .35, .3, .5, .15, .16, lin(255, 245, 225), 1, back=True)
    return m, 24.0


def road_dir(way_ids, centre):
    """direction of the nearest named road, so the monument faces traffic"""
    sys.path.insert(0, str(ROOT / "tools" / "map"))
    import common as C
    w = json.load(open(ROOT / "build/unreal/world.json")); D = json.load(open(ROOT / "build/unreal/world.json.deltas.json"))["delta"]["clifton"]
    ox, oz = w["origin"]["east"], w["origin"]["south"]; g = C.Grid(C.load_config())
    for f in ("karachi-roads.json", "karachi-clifton.json"):
        for e in json.load(open(ROOT / "data/osm" / f))["elements"]:
            if e.get("id") in way_ids and "geometry" in e:
                q = [(lambda E, N: np.array([E - ox + D[0], -N - oz + D[1]]))(*g.en(p["lon"], p["lat"])) for p in e["geometry"]]
                v = q[-1] - q[0]
                return v / np.linalg.norm(v)
    return np.array([1.0, 0.0])


SITES = {"teen_talwar": ((-1516.0, 187.0), lambda: teen_talwar(road_dir({1296469256, 1296469257}, None))),
         "do_talwar": ((-1487.0, 1610.0), lambda: do_talwar(np.array([1.0, 0.0])))}
for name, (C, fn) in SITES.items():
    out = ROOT / "build/hero" / name
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.glb"):
        f.unlink()
    m, r = fn()
    pre = "TT_" if name == "teen_talwar" else "DT_"
    w = GLBWriter(); w.mesh(pre + "Monument", m.prims()); w.write(out / f"{pre}Monument.glb")
    ring = [[C[0] + r * math.cos(2 * math.pi * k / 48), C[1] + r * math.sin(2 * math.pi * k / 48)] for k in range(49)]
    layout = dict(origin=list(C), half=4, prefix=pre, meshes=[pre + "Monument"], clear=[ring], corridor=ring, originals=[], lots=[], extras=[], instances=[],
                  line=[[C[0] - 80 * ROW[0][0], C[1] - 80 * ROW[0][1]], [C[0] + 80 * ROW[0][0], C[1] + 80 * ROW[0][1]]], no_collision=[], proxy_prefix="none", remove_setpieces=[],
                  shots={"front": [80, -(r + 16), 1.7, .1, 0, 12, 24], "far": [80, -(r + 45), 1.7, .1, 0, 12, 35], "side": [80, r + 22, 1.7, .1, 0, 14, 24],
                         "low": [80, -(r + 4), 1.0, .1, 0, 16, 16], "air": [80, -(r + 40), 30, .1, 0, 6, 24],
                         "quarter": [58, -(r + 14), 3.0, 22, 0, 10, 24], "top": [80, -.5, 70, .1, .3, 0, 30]})
    (out / "layout.json").write_text(json.dumps(layout))
    print(name, m.ntris(), "triangles ->", out)
