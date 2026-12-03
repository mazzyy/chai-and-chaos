"""Hero street 1: Burns Road. Real OSM footprints + road line -> detailed shop-houses, pavement, kerbs, poles, wires.
Output: build/hero/burns_road/*.glb + layout.json (positions in world.json metres: east, south).
Data (c) OpenStreetMap contributors (ODbL)."""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import mapbox_earcut as earcut

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402

OUT = ROOT / "build" / "hero" / "burns_road"
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.glb"):
    old.unlink()
WAY, S0, S1 = 204400380, 70, 340                # metres along the road
HALF, DECK = 4.7, 0.30                          # carriageway half width, pavement height
O = np.array([-2890.0, -1640.0])                # local origin (east, south)
K.SHOP_PROPS = []                               # open shops get the real 3D props (shop_props.py)
SEED = 7

world = json.loads((ROOT / "build/unreal/world.json").read_text())
delta = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"]["saddar"]
ox, oz = world["origin"]["east"], world["origin"]["south"]
grid = C.Grid(C.load_config())
osm = json.loads((ROOT / "data/osm/karachi-saddar.json").read_text())


def local(p):
    e, n = grid.en(p["lon"], p["lat"])
    return (e - ox + delta[0] - O[0], -n - oz + delta[1] - O[1])


road, others, polys = None, [], []
for el in osm["elements"]:
    t = el.get("tags", {})
    if el["type"] != "way" or "geometry" not in el:
        continue
    pts = [local(p) for p in el["geometry"]]
    if "highway" in t:
        if el["id"] == WAY:
            road = LineString(pts)
        elif t["highway"] not in ("footway", "steps", "path", "pedestrian"):
            w = {"primary": 14, "secondary": 9.4, "tertiary": 8, "residential": 6.4}.get(t["highway"], 4.5)
            others.append((el["id"], LineString(pts), w, t.get("name")))
    elif "building" in t and len(pts) > 3:
        p = Polygon(pts).buffer(0)
        if p.area > 20:
            polys.append(p)
from shapely.ops import substring  # noqa: E402
seg = substring(road, S0, S1)
zone = seg.buffer(34, cap_style="flat")
carriage = road.buffer(HALF + .35)
blocks, originals = [], []
for p in polys:
    if p.distance(seg) < 14 and p.intersection(zone).area > 25:
        originals.append(p)
        q = p.difference(road.buffer(HALF + 1.9)).simplify(.7)      # nothing may stand on the road
        for g in (q.geoms if q.geom_type == "MultiPolygon" else [q]):
            if g.area > 30:
                blocks.append(Polygon(g.exterior))
allp = unary_union([p for p in polys if p.distance(seg) < 90])
print(f"{len(blocks)} blocks on {seg.length:.0f} m")
rng0 = random.Random(SEED)
signs_pool = []


def signs(rng):
    global signs_pool
    if len(signs_pool) < 12:
        signs_pool = list(range(48))
        rng.shuffle(signs_pool)
    return signs_pool


def triangulate(poly):
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    v = np.concatenate(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    return v, np.asarray(earcut.triangulate_float64(v, ends)).reshape(-1, 3)


def flat(m, mat, poly, y, col=(1, 1, 1), a=1.0):
    x0, y0, x1, y1 = poly.bounds                                # small tiles: ear clipping of long strips with many bends fails
    cells = [poly.intersection(box(x, z, x + 12, z + 12)) for x in np.arange(x0, x1, 12) for z in np.arange(y0, y1, 12)] if x1 - x0 + y1 - y0 > 40 else [poly]
    parts = [q for c in cells for q in (c.geoms if hasattr(c, "geoms") else [c])]
    for g in parts:
        if g.geom_type != "Polygon" or g.area < .02:
            continue
        g = g.buffer(0)
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda q: q.area)
        v, t = triangulate(g)
        for i in t:
            p = [(v[k][0], y, v[k][1]) for k in i]
            m.tri(mat, p, np.array([0, 1.0, 0]), [(v[k][0], v[k][1]) for k in i], col, a)


def outward(a, b):
    d = np.subtract(b, a)
    L = np.hypot(*d)
    return d / L, np.array([d[1], -d[0]]) / L, L


lots, meshes, tris = [], {}, 0
order = list(range(len(K.STYLES)))
last = -1


proxy_vols = []


def prism(m, poly, top, st, rng, seed, front_edges, deck):
    proxy_vols.append((poly, top))
    """side / back walls (with simple windows where they can be seen) and the roof"""
    c = Polygon(poly).exterior.coords
    for a, b in zip(c[:-1], c[1:]):
        d, n, L = outward(a, b)
        if L < .3:
            continue
        mid = (np.array(a) + b) / 2
        if poly.contains(Point(*(mid + n * .05))):
            n = -n
        if any(LineString(e).buffer(.35).contains(Point(*mid)) for e in front_edges):
            continue
        f = K.Frame(m, a, b, n, seed)
        open_side = not allp.contains(Point(*(mid + n * .9)))
        fl = max(1, int(round((top - K.G_H) / K.F_H)))
        if open_side and L > 3.2:
            st2 = dict(st, mat=st["mat"] if st["mat"] != "wpink" else "wcream", balc_p=.12, parapet="plain", surround=False)
            K.facade(f, rng, st2, fl, deck, [], detail=False)
        else:
            bm, bc = rng.choice((("wcream", (236, 230, 220)), ("wconc", (255, 252, 246)), ("plasterold", (176, 166, 150)), ("wcream", (214, 206, 194))))
            f.rect(bm, 0, L, 2.9, top, 0, K.lin(*bc), .75)
            f.rect("wbase", 0, L, 0, 2.9, 0, (1, 1, 1), .85)
            if open_side or not allp.contains(Point(*(mid + n * 1.2))):
                rp_ = random.Random(int(seed * 1e6))
                for _ in range(int(L * 1.6)):
                    ww = rp_.uniform(.35, .6)
                    K.decal(f, rp_, rp_.choice(K.POSTER), rp_.uniform(.4, max(.5, L - .4)), rp_.uniform(.9, 2.2), ww, ww * 1.3)
                for _ in range(int(L * top / 30)):
                    ww = rp_.uniform(.9, 2.2)
                    K.decal(f, rp_, rp_.choice(tuple(K.PATCH) + K.RUNS), rp_.uniform(1.2, max(1.3, L - 1.2)), rp_.uniform(3, max(3.1, top - 2.4)), ww, ww)
            f.box("concrete", 0, L, top, top + .75, -.2, 0, K.lin(150, 142, 130), .6, back=True)
    flat(m, "roof", poly, top + .02, (1, 1, 1), .85)
    K.roof_clutter(m, rng, poly, top, seed)


for bi, blk in enumerate(blocks):
    c = list(blk.exterior.coords)
    rng = random.Random(SEED * 1000 + bi)
    fronts, lot_union = [], []
    for a, b in zip(c[:-1], c[1:]):
        d, n, L = outward(a, b)
        mid = (np.array(a) + b) / 2
        if blk.contains(Point(*(mid + n * .05))):
            n = -n
        pr = road.interpolate(road.project(Point(*mid)))
        to = np.array([pr.x, pr.y]) - mid
        dist = np.hypot(*to)
        if L < 3 or dist > 15 or (n @ to) / max(dist, .1) < .55 or seg.distance(Point(*mid)) > 16:
            continue
        k = max(1, round(L / rng.uniform(9.5, 13.5)))
        cuts = [0] + sorted(L * (i + rng.uniform(-.18, .18)) / k for i in range(1, k)) + [L]
        for u0, u1 in zip(cuts[:-1], cuts[1:]):
            p0, p1 = np.array(a) + d * u0, np.array(a) + d * u1
            dep = rng.uniform(8, 10.5)
            lot = Polygon([p0, p1, p1 - n * dep, p0 - n * dep]).intersection(blk)
            if lot.geom_type != "Polygon":
                lot = max(lot.geoms, key=lambda g: g.area) if hasattr(lot, "geoms") else lot
            if lot.is_empty or lot.area < 8:
                continue
            fronts.append((p0, p1, n, lot))
    covered = []
    for p0, p1, n, lot in fronts:
        lot2 = lot.difference(unary_union(covered)) if covered else lot
        lot2 = max(lot2.geoms, key=lambda g: g.area) if lot2.geom_type == "MultiPolygon" else lot2
        covered.append(lot)
        if lot2.is_empty or lot2.area < 6:
            lot2 = None
        w = float(np.hypot(*(p1 - p0)))
        choices = [i for i in order if i != last]
        if w < 6:
            choices = [i for i in choices if K.STYLES[i]["parapet"] != "gable"] or choices
        si = rng.choice(choices)
        last = si
        order.remove(si)
        if len(order) < 4:
            order = list(range(len(K.STYLES)))
        st = dict(K.STYLES[si])
        j = rng.uniform(.88, 1.1)                                # every house its own shade
        st["wall"] = tuple(min(x * j, 1) for x in st["wall"])
        floors = rng.randint(*st["floors"])
        seed = rng.random()
        m = K.Mesh()
        f = K.Frame(m, p0, p1, n, seed)
        top = K.facade(f, rng, st, floors, DECK, signs(rng))
        if lot2 is not None:
            prism(m, Polygon(lot2.exterior), top, st, rng, seed, [(p0, p1)], DECK)
        lots.append(dict(style=st["name"], floors=floors, w=round(w, 1), tris=m.ntris()))
        meshes[f"BR_Lot_{len(lots):02d}"] = m
    if fronts:
        core = blk.difference(unary_union([l.buffer(.02) for *_, l in fronts]))
    else:
        core = blk
    for g in (core.geoms if hasattr(core, "geoms") else [core]):
        g = g.buffer(-.02)
        if g.geom_type == "Polygon" and g.area > 12:
            m = K.Mesh()
            st = dict(rng.choice(K.STYLES))
            fl = rng.randint(2, 3)
            prism(m, Polygon(g.simplify(.3).exterior), K.G_H + fl * K.F_H, st, rng, rng.random(), [], DECK)
            meshes[f"BR_Core_{bi:02d}_{len(meshes):02d}"] = m
print(f"{len(lots)} shop-houses,", {s: sum(l['style'] == s for l in lots) for s in sorted({l['style'] for l in lots})})

# ------------------------------------------------------------------ ground: road, pavement, kerbs
g = K.Mesh()
cross = unary_union([l.buffer(w / 2, cap_style="flat") for i, l, w, _ in others if l.distance(seg) < 40 and not (l.intersection(road.buffer(1.2)).length > .8 * l.length)])
blk_u = unary_union(blocks)
strip = substring(road, S0 - 6, S1 + 6)
carr = strip.buffer(HALF, cap_style="flat")
flat(g, "road", carr, .115)
pave = strip.buffer(HALF + 9, cap_style="flat").difference(carr).difference(cross).difference(blk_u.buffer(-.04)).difference(allp.difference(blk_u))
pave = [p for p in (pave.geoms if hasattr(pave, "geoms") else [pave]) if p.area > 3 and p.distance(strip) < HALF + .2]
# keep pavement near the building line only
for p in pave:
    flat(g, "slabs", p, DECK)
pu = unary_union(pave)
edge = pu.boundary.intersection(carr.buffer(.15))
lines = [l for l in (edge.geoms if hasattr(edge, "geoms") else [edge]) if l.geom_type == "LineString" and l.length > .4]
from shapely.ops import linemerge  # noqa: E402
lm = linemerge(lines) if len(lines) > 1 else lines[0]
rk = random.Random(5)
for ln in (lm.geoms if hasattr(lm, "geoms") else [lm]):
    s, k = 0.0, 0
    while s + .2 < ln.length:
        e = min(s + .98, ln.length)
        a, b = np.array(ln.interpolate(s).coords[0]), np.array(ln.interpolate(e).coords[0])
        d, n, L = outward(a, b)
        if pu.contains(Point(*((a + b) / 2 + n * .3))):
            n = -n
        if rk.random() > .05 and L > .1:                         # a missing block now and then
            col = K.lin(196, 160, 48) if k % 2 == 0 else K.lin(34, 33, 32)
            if rk.random() < .12:
                col = K.lin(140, 134, 124)
            f = K.Frame(g, a, b, n, rk.random())
            j, t = rk.uniform(-.03, .03), rk.uniform(-.025, .02)
            f.box("kerb", .015, L - .015, 0, DECK + .03 + t, -.22, .08 + j, col, rk.uniform(.25, .75), back=True)
        s += 1.0
        k += 1
meshes["BR_Ground"] = g

# ------------------------------------------------------------------ poles, wires, bunting, clutter
p = K.Mesh()
rp = random.Random(11)
UP = np.array([0, 1.0, 0])


def on_road(s, side, off):
    q = road.interpolate(s)
    q2 = road.interpolate(min(s + .5, road.length))
    d = np.array([q2.x - q.x, q2.y - q.y]); d /= np.hypot(*d) + 1e-9
    n = np.array([d[1], -d[0]]) * side
    return np.array([q.x, 0, q.y]) + np.array([n[0], 0, n[1]]) * off, np.array([d[0], 0, d[1]]), np.array([n[0], 0, n[1]])


poles = {1: [], -1: []}
for side in (1, -1):
    s = S0 + (6 if side == 1 else 17)
    while s < S1:
        base, d, n = on_road(s, side, HALF + .75)
        if not cross.buffer(.5).contains(Point(base[0], base[2])) and not blk_u.contains(Point(base[0], base[2])):
            h = rp.uniform(8.2, 9.4)
            lean = d * rp.uniform(-.35, .35) + n * rp.uniform(-.25, .12)
            top = base + UP * h + lean
            steel = rp.random() < .6
            K.tube(p, "metal" if steel else "wood", base, top, .16 if steel else .17, .09, K.lin(104, 100, 94) if steel else K.lin(92, 74, 58), .4, rp.random(), 10)
            K.tube(p, "concrete", base, base + UP * rp.uniform(.4, .8), .42, .34, K.lin(130, 124, 114), .3, .2, 8, True)
            att = []
            for k, (dy, wd) in enumerate(((.25, 1.0), (.95, .8), (1.7, .6))):
                c = top - UP * dy
                K.tube(p, "metal", c - n * wd, c + n * wd, .045, .045, K.lin(80, 72, 64), .5, 0, 4)
                for t in (-1, -.5, .5, 1):
                    q = c + n * wd * t
                    K.tube(p, "ceramic", q, q + UP * .16, .05, .035, K.lin(214, 208, 198), .7, 0, 6, True)
                    att.append(q + UP * .16)
            for _ in range(rp.randint(1, 4)):                    # boxes strapped to the pole
                y = rp.uniform(1.6, 4.6)
                q = base + (top - base) * (y / h)
                f = K.Frame(p, (q + d * -.2)[[0, 2]], (q + d * .2)[[0, 2]], n[[0, 2]] * rp.choice((-1, 1)), 0)
                f.box("metal", 0, .4, y, y + rp.uniform(.35, .6), .05, .28, K.lin(*rp.choice(((120, 124, 122), (90, 104, 112), (150, 146, 136)))), .4, back=True)
            for _ in range(rp.randint(2, 4)):                    # cable coils hanging on the pole
                y = rp.uniform(3.6, 6.8)
                q = base + (top - base) * (y / h) + n * rp.choice((-1, 1)) * .24
                r = rp.uniform(.18, .4)
                for k in range(10):
                    t0, t1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
                    for o in (0, .03, .06):
                        K.tube(p, "wire", q + d * r * math.cos(t0) + UP * r * 1.2 * math.sin(t0) + n * o, q + d * r * math.cos(t1) + UP * r * 1.2 * math.sin(t1) + n * o, .012, .012, (.018, .018, .02), 1, 0, 3)
            poles[side].append((s, base, top, d, n, att))
        s += rp.uniform(18, 24)
for side in (1, -1):
    for A, B in zip(poles[side][:-1], poles[side][1:]):
        for a, b in zip(A[5], B[5]):
            K.catenary(p, a, b, rp.uniform(.35, 1.0), .011, rp)
        for _ in range(9):                                       # the messy telecom bundle lower down
            ya, yb = rp.uniform(4.6, 6.4), rp.uniform(4.6, 6.4)
            K.catenary(p, A[1] + UP * ya + A[4] * rp.uniform(-.15, .15), B[1] + UP * yb + B[4] * rp.uniform(-.15, .15), rp.uniform(.3, 1.7), rp.uniform(.008, .018), rp)
for i, A in enumerate(poles[1]):                                 # across the street + drops to the houses
    near = sorted(poles[-1], key=lambda B: abs(B[0] - A[0]))[:2]
    for B in near:
        for _ in range(rp.randint(2, 5)):
            K.catenary(p, A[1] + UP * rp.uniform(6, 8), B[1] + UP * rp.uniform(6, 8), rp.uniform(.2, 1.1), .011, rp)
for side in (1, -1):
    for s, base, top, d, n, att in poles[side]:
        for _ in range(rp.randint(5, 9)):
            q = base + n * rp.uniform(2.2, 3.6) + d * rp.uniform(-9, 9) + UP * rp.uniform(4.4, 10)
            K.catenary(p, base + UP * rp.uniform(5.5, 8.0), q, rp.uniform(.2, 1.0), .01, rp, 7)
for s in np.arange(S0 + 12, S1 - 8, 17.0):                        # bunting strings
    a, d, n = on_road(s, 1, HALF + 2.4)
    b, _, _ = on_road(s + rp.uniform(-5, 5), -1, HALF + 2.4)
    a, b, sag = a + UP * rp.uniform(7.2, 8.6), b + UP * rp.uniform(7.2, 8.6), rp.uniform(.5, 1.1)
    K.catenary(p, a, b, sag, .006, rp, 12)
    k = int(np.linalg.norm(b - a) / .42)
    for i in range(1, k):
        t = i / k
        q = a + (b - a) * t - UP * sag * 4 * t * (1 - t)
        e = (b - a) / np.linalg.norm(b - a)
        tw = d * rp.uniform(-.16, .16)
        col = K.lin(28, 92, 56) if i % 3 else K.lin(222, 220, 210)
        p.tri("fabric", [q - e * .13, q + e * .13, q - UP * .32 + tw], d, [(0, 0), (.26, 0), (.13, .3)], col, .9)
rb = random.Random(31)
for s in np.arange(S0 + 20, S1 - 8, 24.0):                       # warm bulb strings over the food street
    a, d, n = on_road(s, 1, HALF + 2.2)
    b, _, _ = on_road(s + rb.uniform(-4, 4), -1, HALF + 2.2)
    a, b, sag = a + UP * rb.uniform(5.6, 6.6), b + UP * rb.uniform(5.6, 6.6), rb.uniform(.5, .9)
    K.catenary(p, a, b, sag, .008, rb, 12)
    k = int(np.linalg.norm(b - a) / .75)
    for i in range(1, k):
        t = i / k
        q = a + (b - a) * t - UP * (sag * 4 * t * (1 - t) + .02)
        K.tube(p, "wire", q, q - UP * .06, .02, .024, (.02, .02, .02), 1, 0, 6)
        K.tube(p, "bulb", q - UP * .06, q - UP * .11, .022, .042, (1, .8, .5), 1, 0, 8)
        K.tube(p, "bulb", q - UP * .11, q - UP * .16, .042, .006, (1, .8, .5), 1, 0, 8)
meshes["BR_Poles"] = p

cl = K.Mesh()
rc = random.Random(23)
pin = pu.buffer(-.35)


def spot(near_road=None):
    for _ in range(60):
        s, side = rc.uniform(S0 + 2, S1 - 2), rc.choice((1, -1))
        q, d, n = on_road(s, side, rc.uniform(HALF + .5, HALF + 3.4) if not near_road else rc.uniform(HALF + .45, HALF + 1.1))
        if pin.contains(Point(q[0], q[2])):
            return q + UP * DECK, d, n
    return None


def cube(m, mat, q, d, n, w, h, dep, col, a=.7):
    f = K.Frame(m, (q - d * w / 2 + n * dep / 2)[[0, 2]], (q + d * w / 2 + n * dep / 2)[[0, 2]], n[[0, 2]], 0)
    f.box(mat, 0, w, q[1], q[1] + h, -dep, 0, col, a, back=True)


def turn(d, n):
    t = rc.uniform(0, 6.28)
    d2 = d * math.cos(t) + n * math.sin(t)
    return d2, np.array([d2[2], 0, -d2[0]])


CR = [K.lin(*c) for c in ((186, 60, 48), (46, 88, 142), (220, 180, 60), (60, 120, 78), (226, 222, 212))]
for _ in range(90):                                              # crates, boxes, sacks, drums, cylinders
    sp = spot()
    if not sp:
        continue
    q, d, n = sp
    d, n = turn(d, n)
    k = rc.random()
    if k < .3:
        for i in range(rc.randint(1, 4)):
            cube(cl, "metal", q + UP * .29 * i, d, n, .48, .27, .34, rc.choice(CR), .55)
    elif k < .55:
        for i in range(rc.randint(1, 3)):
            cube(cl, "fabric", q + UP * .34 * i + d * rc.uniform(-.05, .05), d, n, rc.uniform(.4, .6), .34, .4, K.lin(168, 130, 88), .6)
    elif k < .72:
        for i in range(rc.randint(1, 3)):
            K.tube(cl, "fabric", q + d * .4 * i, q + d * .4 * i + UP * .3, .24, .27, K.lin(188, 176, 150), .6, 0, 9)
            K.tube(cl, "fabric", q + d * .4 * i + UP * .3, q + d * .4 * i + UP * .55, .27, .1, K.lin(188, 176, 150), .6, 0, 9, True)
    elif k < .86:
        K.tube(cl, "metal", q, q + UP * .88, .29, .29, rc.choice(CR[:2] + [K.lin(60, 60, 58)]), .4, 0, 14, True)
    else:
        K.tube(cl, "metal", q, q + UP * .5, .17, .17, K.lin(170, 60, 44), .5, 0, 12)
        K.tube(cl, "metal", q + UP * .5, q + UP * .62, .17, .07, K.lin(170, 60, 44), .5, 0, 12, True)
for _ in range(46):                                              # plastic chairs and stools
    sp = spot()
    if not sp:
        continue
    q, d, n = sp
    d, n = turn(d, n)
    col = K.lin(*rc.choice(((216, 176, 64), (210, 206, 196), (150, 40, 36), (92, 124, 160))))
    chair = rc.random() < .65
    sh = .42
    for a in (-.2, .2):
        for b in (-.2, .2):
            K.tube(cl, "plastic", q + d * a + n * b, q + d * a * .85 + n * b * .85 + UP * sh, .022, .028, col, .8, 0, 5)
    cube(cl, "plastic", q + UP * sh, d, n, .44, .04, .42, col, .8)
    if chair:
        for i in range(5):
            cube(cl, "plastic", q + UP * (sh + .04) - n * .2 + d * (i - 2) * .09, d, n, .06, .42, .03, col, .8)
        cube(cl, "plastic", q + UP * (sh + .4) - n * .2, d, n, .46, .07, .035, col, .8)
        for a in (-.22, .22):
            cube(cl, "plastic", q + UP * (sh + .2) + d * a, d, n, .04, .03, .4, col, .8)
for _ in range(12):                                              # folding tables
    sp = spot()
    if sp:
        q, d, n = sp
        col = K.lin(*rc.choice(((120, 90, 60), (190, 186, 176), (60, 90, 110))))
        cube(cl, "wood", q + UP * .72, d, n, 1.1, .04, .7, col, .6)
        for a in (-.45, .45):
            for b in (-.28, .28):
                K.tube(cl, "metal", q + d * a + n * b, q + d * a + n * b + UP * .72, .018, .018, (.08, .08, .08), .6, 0, 5)
for _ in range(1500):                                            # litter: paper, wrappers, leaves
    s, side = rc.uniform(S0, S1), rc.choice((1, -1))
    off = HALF + rc.choice((rc.gauss(-.25, .25), rc.uniform(-4, 3.4), rc.gauss(.2, .3)))
    q, d, n = on_road(s, side, off)
    P2 = Point(q[0], q[2])
    if blk_u.contains(P2):
        continue
    y = DECK + .012 if pu.contains(P2) else .13
    d, n = turn(d, n)
    w, h = rc.uniform(.02, .07), rc.uniform(.02, .055)
    z = [rc.uniform(0, .035) for _ in range(4)]
    col = K.lin(*rc.choice(((226, 222, 212), (200, 190, 170), (170, 150, 120), (150, 60, 50), (70, 100, 140), (110, 100, 60), (196, 176, 120))))
    q = q + UP * y
    cl.quad("fabric", [q - d * w - n * h + UP * z[0], q + d * w - n * h + UP * z[1], q + d * w + n * h + UP * z[2], q - d * w + n * h + UP * z[3]], UP, [(0, 0), (w, 0), (w, h), (0, h)], col, .8)
for _ in range(420):                                             # rubble + dust heaps along the kerb
    s, side = rc.uniform(S0, S1), rc.choice((1, -1))
    q, d, n = on_road(s, side, HALF + rc.choice((-.2, 2.6)) + rc.gauss(0, .25))
    if blk_u.contains(Point(q[0], q[2])):
        continue
    y = DECK if pu.contains(Point(q[0], q[2])) else .115
    d, n = turn(d, n)
    w = rc.uniform(.03, .12)
    cube(cl, "concrete", q + UP * (y - .01), d, n, w, w * rc.uniform(.4, .8), w * rc.uniform(.6, 1.2), K.lin(150, 140, 124), .5)
meshes["BR_Clutter"] = cl

# ------------------------------------------------------------------ parked vehicles, stalls, trees (separate assets, placed in Unreal)
extras, rv = [], random.Random(41)
bad = cross.buffer(2.2)
PROP = "/Game/Jinnistan/Props/{0}/StaticMeshes/{0}"
VEH = "/Game/Jinnistan/Hero/vehicles/{0}/StaticMeshes/{0}"


def put(path, q, up, f, kind, scale=1.0):
    extras.append(dict(mesh=path, e=float(q[0] + O[0]), s=float(q[2] + O[1]), up=float(up), yaw=math.degrees(math.atan2(f[2], f[0])), kind=kind, scale=scale))


KINDS = (("car", 4.7, 34), ("pickup", 5.1, 10), ("van", 5.0, 9), ("rick", 3.3, 17), ("bikes", 4.2, 26), ("cart", 3.2, 6))
for side in (1, -1):
    s = S0 + 5
    while s < S1 - 5:
        kd, ln, _ = rv.choices(KINDS, [k[2] for k in KINDS])[0]
        n_b = rv.randint(3, 7) if kd == "bikes" else 0
        ln = n_b * .74 + .7 if n_b else ln
        q, d, n = on_road(s + ln / 2, side, HALF - 1.02)
        q0, _, _ = on_road(s, side, HALF - 1)
        q1, _, _ = on_road(s + ln, side, HALF - 1)
        if not any(bad.contains(Point(w[0], w[2])) for w in (q, q0, q1)):
            f = d * side
            t = rv.uniform(-.05, .05)
            f2 = f * math.cos(t) + n * math.sin(t)
            if kd == "car":
                put(VEH.format(rv.choice(("VH_Hatch0", "VH_Hatch1", "VH_Hatch2", "VH_Hatch3", "VH_Sedan0", "VH_Sedan1"))), q, .115, f2, "preview")
            elif kd == "pickup":
                put(VEH.format(f"VH_Pickup{rv.randrange(2)}"), q, .115, f2, "preview")
            elif kd == "van":
                put(VEH.format(f"VH_Van{rv.randrange(2)}"), q, .115, f2, "preview")
            elif kd == "rick":
                put(VEH.format(f"VH_Rickshaw{rv.randrange(3)}"), q, .115, f2, "preview")
            elif kd == "bikes":
                for i in range(n_b):
                    b, d_, n_ = on_road(s + .5 + i * .74, side, HALF - .95 + rv.uniform(-.12, .1))
                    t = rv.uniform(-.28, .28) + .35
                    put(VEH.format(f"VH_Bike{rv.choice((0, 1, 1, 2))}"), b, .115, n_ * math.cos(t) + d_ * math.sin(t), "preview")
            else:
                put(PROP.format("SM_FoodCart"), q, .115, -n, "approved")
        s += ln + rv.choice((rv.uniform(.3, 1.2), rv.uniform(.3, 1.2), rv.uniform(3, 10)))
for side in (1, -1):
    for s in (S0 + 34, S0 + 118, S0 + 205):
        q, d, n = on_road(s + side * 9, side, HALF + 1.7)
        if pin.contains(Point(q[0], q[2])):
            put(PROP.format("SM_ChaiStall"), q, DECK, -n, "approved")
    s = S0 + (16 if side == 1 else 27)
    while s < S1:
        q, d, n = on_road(s, side, HALF + 1.0)
        P_ = Point(q[0], q[2])
        if pin.contains(P_) and blk_u.distance(P_) > 1.7 and all(np.hypot(*(b[1] - q)[[0, 2]]) > 3.2 for b in poles[side]):
            put(VEH.format(rv.choice(("VH_TreeNeem0", "VH_TreeNeem1", "VH_TreeNeem1", "VH_TreeBanyan"))), q, DECK - .05, d * math.cos(s) + n * math.sin(s), "preview", rv.uniform(.72, .95))
        s += rv.uniform(21, 30)
print({k: sum(x["kind"] == k for x in extras) for k in ("approved", "preview")}, "extras")

# ------------------------------------------------------------------ simple inner volumes (upper floors) for Lumen / distance fields
for i, (poly, top) in enumerate(proxy_vols):
    q = poly.buffer(-.5, join_style="mitre")
    for j, g_ in enumerate(q.geoms if hasattr(q, "geoms") else [q]):
        if g_.geom_type != "Polygon" or g_.area < 4:
            continue
        px = K.Mesh()
        c = list(Polygon(g_.exterior).simplify(.2).exterior.coords)
        base = Polygon(c)
        for a, b in zip(c[:-1], c[1:]):
            d, n, L_ = outward(a, b)
            if base.contains(Point(*((np.array(a) + b) / 2 + n * .05))):
                n = -n
            K.Frame(px, a, b, n, 0).rect("concrete", 0, L_, K.G_H + .1, top - .15, 0, K.lin(160, 150, 136), 1)
        flat(px, "concrete", base, top - .15)
        for t in triangulate(base)[1]:
            v = triangulate(base)[0]
            px.tri("concrete", [(v[k][0], K.G_H + .1, v[k][1]) for k in t], np.array([0, -1.0, 0]), [(0, 0)] * 3)
        meshes[f"BR_Proxy_{i:02d}_{j}"] = px

# ------------------------------------------------------------------ write
tot = 0
for name, m in meshes.items():
    if not m.ntris():
        continue
    w = GLBWriter()
    w.mesh(name, m.prims())
    w.write(OUT / f"{name}.glb")
    tot += m.ntris()
clear = [[[float(x + O[0]), float(y + O[1])] for x, y in b.buffer(.6).exterior.coords] for b in blocks]
corr = strip.buffer(HALF + 4.2, cap_style="flat")
layout = dict(origin=O.tolist(), half=HALF, meshes=sorted(meshes), clear=clear,
              corridor=[[float(x + O[0]), float(y + O[1])] for x, y in corr.exterior.coords],
              line=[[float(x + O[0]), float(y + O[1])] for x, y in seg.coords], lots=lots, extras=extras,
              originals=[[[float(x + O[0]), float(y + O[1])] for x, y in p.exterior.coords] for p in originals for p in (p.geoms if hasattr(p, "geoms") else [p])],
              shops=__import__("shop_props").instances(K.SHOP_PROPS, O))
print(len(layout["shops"]), "shop props")
(OUT / "layout.json").write_text(json.dumps(layout))
print(f"{len(meshes)} meshes, {tot:,} triangles ->", OUT)
