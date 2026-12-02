"""Clifton seafront mall block (inspired by the real waterfront mall at Marine Promenade; fictional name, no real logos):
mall podium, glass office/hotel towers, apartment blocks, dual roads with medians and palms, footpaths, parking, sand.
Buildings come from the real OSM footprints and storey counts around the mall. Our own facades.
Output: build/hero/clifton_mall/*.glb + layout.json.  Data (c) OpenStreetMap contributors (ODbL)."""
import json
import math
import random
import sys
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon, MultiPolygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
from kit import lin, tube  # noqa: E402

NAME, PREFIX = "clifton_mall", "CM_"
OUT = ROOT / "build" / "hero" / NAME
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.glb"):
    old.unlink()
CENTRE, RADIUS = (-1900.0, 3600.0), 250.0
UP = np.array([0, 1.0, 0])
FLOOR = 3.5
rng = random.Random(41)

world = json.loads((ROOT / "build/unreal/world.json").read_text())
delta = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"]["clifton"]
ox, oz = world["origin"]["east"], world["origin"]["south"]
grid = C.Grid(C.load_config())
osm = json.loads((ROOT / "data/osm/karachi-clifton.json").read_text())
G = lambda p: (lambda e, n: (e - ox + delta[0], -n - oz + delta[1]))(*grid.en(p["lon"], p["lat"]))
O = np.array(CENTRE)
sh = lambda g: translate(g, -O[0], -O[1])
area = Point(0, 0).buffer(RADIUS)
HALFW = {"primary": 5.6, "primary_link": 4.0, "secondary": 4.6, "tertiary": 4.0, "residential": 3.2, "service": 2.8, "unclassified": 3.2}
roads, blds, parks, sand = [], [], [], []
for el in osm["elements"]:
    t = el.get("tags", {})
    if el["type"] != "way" or "geometry" not in el:
        continue
    pts = [G(p) for p in el["geometry"]]
    if "highway" in t and t["highway"] in HALFW and len(pts) > 1:
        L = sh(LineString(pts))
        if L.distance(Point(0, 0)) < RADIUS + 30:
            roads.append((L, HALFW[t["highway"]], t["highway"], t.get("name", "")))
    elif len(pts) > 3:
        p = sh(Polygon(pts).buffer(0))
        if p.is_empty or p.distance(Point(0, 0)) > RADIUS:
            continue
        if "building" in t and p.area > 60:
            lv = t.get("building:levels", "")
            blds.append(dict(poly=p, levels=int(lv) if lv.isdigit() else None, name=t.get("name", ""), kind=t["building"]))
        elif t.get("amenity") == "parking":
            parks.append(p)
        elif t.get("natural") == "sand":
            sand.append(p)
print(len(roads), "roads,", len(blds), "buildings,", len(parks), "parkings")


def edges(poly):
    """outer edges of a polygon with outward normals: (a, b, n2d, length)"""
    poly = orient(poly.simplify(.3), 1.0)
    c = list(poly.exterior.coords)
    out = []
    for a, b in zip(c[:-1], c[1:]):
        a, b = np.array(a), np.array(b)
        d = b - a
        L = float(np.linalg.norm(d))
        if L < .4:
            continue
        n = np.array([d[1], -d[0]]) / L
        if poly.contains(Point(*((a + b) / 2 + n * .05))):
            n = -n
        out.append((a, b, n, L))
    return out


def cap(m, mat, poly, y, col, a=1.0, down=False):
    for g in (poly.geoms if isinstance(poly, MultiPolygon) else [poly]):
        g = orient(g, 1.0)
        rings = [np.array(g.exterior.coords[:-1])] + [np.array(r.coords[:-1]) for r in g.interiors]
        V = np.concatenate(rings).astype(np.float32)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        idx = earcut.triangulate_float32(V, ends).reshape(-1, 3)
        for t in idx:
            p = [np.array([V[k][0], y, V[k][1]]) for k in t]
            m.tri(mat, p, -UP if down else UP, [(V[k][0], V[k][1]) for k in t], col, a, 0)


# ------------------------------------------------------------------ facade kits
def glass_tower(m, poly, H, seed, tint):
    """office / hotel tower: 3-storey stone base, blue-green curtain wall with white mullion caps and bands, set-back crown"""
    r = random.Random(seed)
    gl = lin(*tint)
    mul = lin(*r.choice(((236, 238, 238), (214, 218, 220), (190, 196, 200))))
    base_h, crown = 12.0, H * .9
    top_poly = poly.buffer(-2.2, join_style="mitre")
    if top_poly.is_empty or top_poly.geom_type != "Polygon":
        top_poly = poly
    for a, b, n, L in edges(poly):                                       # base: stone, tall lobby glass, canopy
        f = K.Frame(m, a, b, n, seed)
        hol = [(u0, u0 + 4.0, 0, 7.5, 0) for u0 in np.arange(2, L - 5, 6.5)]
        f.wall("cslab", 0, L, 0, base_h, hol, lin(255, 255, 255), 0, .9)
        for h in hol:
            f.rect("glass", h[0], h[1], 0, 7.5, -.22, gl, 1)
            f.box("metal", h[0], h[1], 3.6, 3.7, -.22, -.1, mul, .8)
        f.box("metal", -.4, L + .4, 7.8, 8.2, 0, 2.2, mul, .8, back=True)
    for a, b, n, L in edges(poly):                                       # shaft
        f = K.Frame(m, a, b, n, seed)
        f.rect("glass", 0, L, base_h, crown, 0, gl, 1)
        nv = max(1, int(L / 1.5))
        for k in range(nv + 1):
            u = L * k / nv
            deep = k % 4 == 0
            f.box("metal", u - (.12 if deep else .04), u + (.12 if deep else .04), base_h, crown, 0, .5 if deep else .12, mul, .85)
        y, fl = base_h, 0
        while y < crown - 1:
            band = fl % 4 == 0
            f.box("metal", 0, L, y - (.25 if band else .04), y + (.25 if band else .04), 0, .3 if band else .1, mul, .85)
            y += FLOOR
            fl += 1
    for a, b, n, L in edges(top_poly):                                   # crown: set back, open fins
        f = K.Frame(m, a, b, n, seed)
        f.rect("glass", 0, L, crown, H, 0, gl, 1)
        for u in np.arange(0, L, 1.2):
            f.box("metal", u, u + .14, crown, H + 4, 0, .6, mul, .85)
        f.box("metal", -.2, L + .2, H + 3.6, H + 4.0, -.3, .6, mul, .85, back=True)
    cap(m, "roof", poly.difference(top_poly).buffer(0), crown, lin(200, 200, 196), .7)
    cap(m, "roof", top_poly, H, lin(170, 170, 166), .6)


def podium(m, poly, H, seed, roads_u):
    """mall podium: double-height shop glass at the bottom, big blank stone above, one high glass ribbon, white vertical
    feature fins in groups, glass atria at the main entrance and the corners, light-box panels (no brand)"""
    r = random.Random(seed)
    es = edges(poly)
    main = max(es, key=lambda e: e[3] * (2 if roads_u.distance(Point(*((e[0] + e[1]) / 2))) < 25 else 1))
    gl = lin(120, 150, 160)
    for a, b, n, L in es:
        f = K.Frame(m, a, b, n, seed)
        f.rect("glass", 0, L, 0, 7.0, 0, gl, 1)                                       # shop windows
        for u in np.arange(0, L, 6.0):
            f.box("cslab", u, u + .6, 0, 7.0, 0, .3, lin(255, 255, 255), .9)
            if u + 6 <= L:                                                         # lit shop behind the glass: back wall, ceiling light, racks
                f.rect("glow", u + .6, u + 6, .2, 6.8, -4.0, lin(*r.choice(((250, 236, 214), (236, 240, 246), (252, 226, 200), (226, 236, 230)))), 1)
                f.rect("concrete", u + .6, u + 6, 6.8, 6.81, -4.0, lin(240, 240, 236), .8)
                f.box("glow", u + 1, u + 5.6, 6.4, 6.5, -3.5, -.6, lin(255, 250, 240), 1)
                for k in range(r.randint(1, 3)):
                    x = u + r.uniform(1, 4.8)
                    f.box("metal", x, x + r.uniform(.5, 1.2), 0, r.uniform(1.2, 2.2), -r.uniform(1.4, 3.0), -r.uniform(.8, 1.3), lin(*r.choice(((40, 40, 44), (200, 60, 60), (230, 230, 226), (60, 90, 140)))), .8)
                f.box("glow", u + 1.2, u + 5.4, 7.75, 8.6, 3.0, 3.06, lin(*r.choice(((255, 255, 255), (250, 220, 120), (200, 230, 255)))), 1)   # blank shop sign light box
        f.box("metal", -.2, L + .2, 7.0, 7.6, 0, 3.0, lin(236, 236, 232), .85, back=True)   # continuous canopy
        f.rect("cslab", 0, L, 7.6, H, 0, lin(255, 255, 255), .9)
        if L > 20:
            f.rect("glass", 1, L - 1, 15.0, 17.2, .02, gl, 1)
            f.box("metal", .9, L - .9, 17.2, 17.5, 0, .5, lin(236, 236, 232), .85)
            for g0 in np.arange(4, L - 8, 18):                                     # fin groups
                for k in range(5):
                    u = g0 + k * .55
                    f.box("metal", u, u + .14, 7.6, H + 1.5, 0, .9, lin(246, 246, 244), .85)
            if L > 40 and r.random() < .8:
                u0 = L * r.uniform(.6, .8)
                f.box("glow", u0, u0 + 9, H - 6, H - 1, .05, .25, lin(240, 236, 228), 1)  # light-box panel
        f.box("cslab", -.2, L + .2, H, H + 1.2, -.3, .35, lin(240, 234, 222), .9, back=True)
        if a is main[0] or (L > 25 and r.random() < .35):                           # glass atrium
            u0, u1 = L / 2 - (12 if a is main[0] else 6), L / 2 + (12 if a is main[0] else 6)
            f.box("glass", u0, u1, 0, H + 5, 0, 2.0, gl, 1)
            for u in np.arange(u0, u1 + .1, 2.0):
                f.box("metal", u - .07, u + .07, 0, H + 5, 2.0, 2.15, lin(236, 236, 232), .85)
            for y in np.arange(4.5, H + 5, 4.5):
                f.box("metal", u0, u1, y - .07, y + .07, 2.0, 2.15, lin(236, 236, 232), .85)
            f.box("metal", u0 - .3, u1 + .3, H + 5, H + 5.6, -.5, 2.4, lin(236, 236, 232), .85, back=True)
            if a is main[0]:
                f.box("metal", u0 - 4, u1 + 4, 6.0, 6.5, 2.2, 10, lin(240, 240, 236), .85, back=True)   # drop-off canopy
                for u in (u0 - 3, u1 + 3):
                    for w in (5, 9.4):
                        f.box("metal", u - .2, u + .2, 0, 6.0, w, w + .4, lin(200, 200, 196), .8)
    cap(m, "roof", poly, H, lin(176, 174, 168), .6)
    c = poly.representative_point()
    for k in range(10):
        x, z = c.x + r.uniform(-30, 30), c.y + r.uniform(-30, 30)
        if poly.buffer(-5).contains(Point(x, z)):
            fb = K.Frame(m, (x - 2, z), (x + 2, z), (0, 1), seed)
            fb.box("metal", 0, 4, H, H + 2.4, -3, 0, lin(190, 190, 186), .6, back=True)


def apartments(m, poly, floors, seed, roads_u):
    """Clifton apartment / office block: cream or white, window grid, balconies on street faces, shops at the bottom"""
    r = random.Random(seed)
    mat, col = r.choice((("cwhite", lin(250, 248, 244)), ("ccream", lin(255, 255, 255)), ("cwhite2", lin(244, 236, 222)), ("cgrey", lin(230, 230, 230))))
    fr = lin(*r.choice(((40, 40, 42), (230, 230, 226), (110, 80, 60))))
    H = 4.4 + floors * 3.2
    for a, b, n, L in edges(poly):
        f = K.Frame(m, a, b, n, seed)
        street = roads_u.distance(Point(*((a + b) / 2 + n * 3))) < 14
        # ground floor
        if street and L > 4:
            hol = [(u, u + 3.2, 0, 3.4, 0) for u in np.arange(.8, L - 3.6, 4.0)]
            f.wall(mat, 0, L, 0, 4.4, hol, col, 0, .55)
            for h in hol:
                f.rect("glass", h[0], h[1], 0, 3.4, -.22, lin(90, 100, 104), 1)
                if r.random() < .4:
                    f.rect("shutter", h[0], h[1], 2.2, 3.4, -.15, lin(200, 200, 196), .6)
                f.box("metal", h[0] - .1, h[1] + .1, 3.5, 4.1, 0, .12, lin(*r.choice(((200, 40, 40), (30, 90, 160), (240, 200, 60), (40, 40, 40)))), .7)   # blank sign board
        else:
            f.rect(mat, 0, L, 0, 4.4, 0, col, .55)
        f.box("concrete", 0, L, 4.3, 4.55, 0, .25, col, .7)
        for k in range(floors):
            y0 = 4.4 + k * 3.2
            hol = [(u, u + 1.4, y0 + .9, y0 + 2.5, 0) for u in np.arange(.9, L - 1.6, 2.6)] if L > 2.6 else []
            f.wall(mat, 0, L, y0, y0 + 3.2, hol, col, 0, .6)
            for h in hol:
                f.rect("glass", h[0], h[1], h[2], h[3], -.16, (1, 1, 1), 1)
                f.box("metal", (h[0] + h[1]) / 2 - .03, (h[0] + h[1]) / 2 + .03, h[2], h[3], -.16, -.1, fr, .8)
            if street and L > 6 and k % 1 == 0 and r.random() < .7:          # balcony strip
                for u in np.arange(1.2, L - 3, 5.2):
                    f.box("concrete", u, u + 3.4, y0 - .05, y0 + .12, 0, 1.1, col, .7)
                    f.box("metal", u, u + 3.4, y0 + .12, y0 + 1.05, 1.05, 1.08, lin(50, 50, 52), .7)
                    if r.random() < .5:
                        K.ac_unit(f, r, u + .6, y0 + .15, .1)
        f.box("concrete", -.05, L + .05, H, H + .9, -.2, .05, col, .6, back=True)
    cap(m, "roof", poly, H, lin(176, 170, 160), .5)
    K.roof_clutter(m, r, poly, H, seed)
    return H


# ------------------------------------------------------------------ build
meshes = {}
roads_u = unary_union([L.buffer(h) for L, h, *_ in roads])
for i, B in enumerate(blds):
    m = K.Mesh()
    p, lv, nm = B["poly"], B["levels"], B["name"]
    if "Mall" in nm:
        podium(m, p, 26.0, i, roads_u)
        kind = "mall"
    elif lv and lv >= 13 or B["kind"] == "commercial" and p.area > 1500:
        H = {"Habour Front": 150.0, "Dolmen Executive Tower": 118.0}.get(nm, (lv or 28) * FLOOR + 8)
        glass_tower(m, p, H, i, rng.choice(((120, 170, 180), (110, 150, 176), (140, 176, 170))))
        kind = "tower"
    else:
        apartments(m, p, lv or rng.choice((3, 4, 4, 5, 6)), i, roads_u)
        kind = "block"
    meshes[f"{PREFIX}B{i:03d}_{kind}"] = m
    px = K.Mesh()
    cap(px, "concrete", p.buffer(-.8), 1.0, lin(150, 150, 150))
    meshes[f"{PREFIX}Proxy_{i:03d}"] = px

# ------------------------------------------------------------------ ground: roads, kerbed footpaths, parking, sand, plaza
gnd = K.Mesh()
inner = area.buffer(20)
road_poly = roads_u.intersection(inner)
park_poly = unary_union(parks).intersection(inner).difference(road_poly) if parks else Polygon()
foot = unary_union([L.buffer(h + 3.6) for L, h, *_ in roads]).intersection(inner).difference(road_poly)
bfoot = unary_union([B["poly"].buffer(6) for B in blds]).intersection(inner).difference(road_poly).difference(park_poly)
plaza = unary_union([foot, bfoot])
rest = inner.difference(road_poly).difference(plaza).difference(park_poly)
cap(gnd, "road", road_poly, .04, lin(118, 116, 112), .55)
cap(gnd, "road", park_poly, .05, lin(128, 126, 122), .5)
cap(gnd, "slabs", plaza.difference(park_poly), .2, lin(*rng.choice(((214, 176, 160), (200, 196, 188)))), .6)
cap(gnd, "verge", rest, .1, lin(236, 226, 210), .5)
for g in (road_poly.geoms if hasattr(road_poly, "geoms") else [road_poly]):          # kerb faces along every road edge
    for ring in [g.exterior] + list(g.interiors):
        c = list(ring.coords)
        for a, b in zip(c[:-1], c[1:]):
            mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if not plaza.buffer(.2).contains(mid):
                continue
            if np.hypot(b[0] - a[0], b[1] - a[1]) < .05:
                continue
            n = np.array([b[1] - a[1], a[0] - b[0]]); n /= np.linalg.norm(n)
            if road_poly.contains(Point(mid.x + n[0] * .1, mid.y + n[1] * .1)):
                n = -n
            k = int(np.hypot(b[0] - a[0], b[1] - a[1]) // 1.0) + 1
            f = K.Frame(gnd, a, b, -n, 0)
            for j in range(k):                                           # painted black/yellow kerb stones
                u0, u1 = f.L * j / k, f.L * (j + 1) / k
                f.rect("paint", u0, u1, .04, .2, 0, lin(230, 196, 60) if j % 2 else lin(40, 40, 40), .5)
for P in parks:                                                          # bay lines
    pp = P.intersection(inner)
    if pp.is_empty or pp.area < 200:
        continue
    mr = pp.minimum_rotated_rectangle
    c = list(mr.exterior.coords)
    d0, d1 = np.array(c[1]) - np.array(c[0]), np.array(c[2]) - np.array(c[1])
    if np.linalg.norm(d0) < np.linalg.norm(d1):
        c = c[1:] + c[1:2]
        d0, d1 = d1, d0
    A = np.array(c[0])
    t0, t1 = d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)
    for row in np.arange(2, np.linalg.norm(d1) - 2, 13):
        for u in np.arange(1, np.linalg.norm(d0), 2.6):
            for w0 in (0, 7.5):
                p0 = A + t0 * u + t1 * (row + w0)
                if pp.contains(Point(*p0)):
                    f = K.Frame(gnd, p0, p0 + t1 * 5, t0, 0)
                    f.box("paint", 0, 5, .055, .06, -.06, .06, lin(240, 240, 236), .6, back=True)
cap(gnd, "verge", unary_union(sand).intersection(inner).difference(road_poly) if sand else Polygon(), .12, lin(244, 230, 206), .5)
meshes[f"{PREFIX}Ground"] = gnd

# ------------------------------------------------------------------ palms on medians and along the promenade, lamps
inst = []
poles = K.Mesh()
for L, h, hw, nm in roads:
    if hw not in ("primary", "secondary"):
        continue
    s = rng.uniform(3, 9)
    while s < L.length:
        p = L.interpolate(s)
        q = L.interpolate(min(s + 1, L.length))
        t = np.array([q.x - p.x, q.y - p.y]); t /= np.linalg.norm(t) + 1e-9
        n = np.array([-t[1], t[0]])
        for side in (1, -1):
            b = np.array([p.x, p.y]) + n * side * (h + 1.8)
            if not inner.contains(Point(*b)) or roads_u.contains(Point(*b)) or any(B["poly"].buffer(1.5).contains(Point(*b)) for B in blds):
                continue
            if hw == "primary" or rng.random() < .5:
                inst.append(dict(glb=str(ROOT / "build/hero/nature/NT_Palm.glb"), e=b[0] + O[0], s=b[1] + O[1], y=.2, yaw=rng.uniform(0, 360), scale=rng.uniform(.9, 1.2), kind="palm"))
            if (int(s) // 14) % 2 == 0:                                  # double-arm street lamp
                B3 = np.array([b[0] - t[0] * 3, .2, b[1] - t[1] * 3])
                tube(poles, "metal", B3, B3 + UP * 10, .11, .07, lin(160, 162, 160), .5, 0, 8)
                for sg in (1, -1):
                    tip = B3 + UP * 10 + np.array([n[0], 0, n[1]]) * sg * 2.2
                    tube(poles, "metal", B3 + UP * 9.6, tip, .045, .045, lin(160, 162, 160), .5, 0, 6)
                    fh = K.Frame(poles, tip[[0, 2]] - t * .3, tip[[0, 2]] + t * .3, np.array([n[0], n[1]]) * sg, 0)
                    fh.box("metal", 0, .6, 9.85, 10.05, -.3, .3, lin(70, 72, 72), .6, back=True)
                    fh.box("glow", .05, .55, 9.84, 9.85, -.25, .25, lin(255, 240, 210), 1, back=True)
        s += rng.uniform(11, 15)
meshes[f"{PREFIX}Poles"] = poles

tot = 0
for name, m in meshes.items():
    if not m.ntris():
        continue
    w = GLBWriter()
    w.mesh(name, m.prims())
    w.write(OUT / f"{name}.glb")
    tot += m.ntris()
W_ = lambda g: [[float(x + O[0]), float(y + O[1])] for x, y in g.exterior.coords]
mall = next(B for B in blds if "Mall" in B["name"])
ent = mall["poly"].centroid
L0 = min(roads, key=lambda r: r[0].distance(mall["poly"]))[0]
pa = L0.interpolate(L0.project(ent))
d = np.array([ent.x - pa.x, ent.y - pa.y]); d /= np.linalg.norm(d)
side = np.array([-d[1], d[0]])
line = [[float(pa.x + side[0] * k + O[0]), float(pa.y + side[1] * k + O[1])] for k in np.linspace(-120, 120, 25)]
tw = json.loads((ROOT / "build/hero/towers/layout.json").read_text())["towers"]
layout = dict(origin=O.tolist(), half=5.6, prefix=PREFIX, meshes=sorted(meshes), clear=[W_(B["poly"].buffer(1)) for B in blds], corridor=W_(area),
              line=line, lots=[], extras=[], originals=[W_(B["poly"]) for B in blds], instances=inst,
              no_collision=[f"{PREFIX}Poles"], proxy_prefix=f"{PREFIX}Proxy", remove_setpieces=[],
              shots={"front": [120, 24, 1.7, 10, -30, 14, 22], "road": [30, 2, 1.7, 80, 0, 8, 24], "drone": [60, 170, 110, 70, -90, 10, 22],
                     "plaza": [100, 9, 1.7, 30, -35, 9, 20]},
              preview_towers=[dict(glb=str(ROOT / f"build/hero/towers/{t['mesh']}.glb"), e=t["e"], s=t["s"], yaw=t["yaw"]) for t in tw if t["mesh"] == "TW_Icon"])
(OUT / "layout.json").write_text(json.dumps(layout, default=float))
print(f"{len(meshes)} meshes, {tot:,} triangles, {len(inst)} palms ->", OUT)
