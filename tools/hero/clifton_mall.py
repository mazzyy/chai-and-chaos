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
import landmark_kit as LK  # noqa: E402
import billboard_kit as BB
N_ADS_ = BB.N_ADS  # noqa: E402
import traffic_kit as TK  # noqa: E402
import props_place as PP  # noqa: E402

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


def frame_of(poly, sea=(0, 1)):
    """centre, long axis d, across axis n (pointing to the sea), length, width of a footprint"""
    mr = poly.minimum_rotated_rectangle
    c = list(mr.exterior.coords)
    e0, e1 = np.array(c[1]) - np.array(c[0]), np.array(c[2]) - np.array(c[1])
    if np.linalg.norm(e0) < np.linalg.norm(e1):
        e0, e1 = e1, e0
    d, L, W = e0 / np.linalg.norm(e0), float(np.linalg.norm(e0)), float(np.linalg.norm(e1))
    n = np.array([-d[1], d[0]])
    if n @ np.array(sea) < 0:
        n = -n
    cc = np.array(mr.centroid.coords[0])
    return cc, d, n, L, W


def floors(m, ring_fn, H, glass, band, k_floor=3.6):
    """curtain wall by floors: glass, then a thin light spandrel band; ring_fn(y) -> list of (x, z) around the tower"""
    y = 0.0
    while y < H - .1:
        for y0, y1, mat, col in ((y, min(y + k_floor - .7, H), "glass", glass), (min(y + k_floor - .7, H), min(y + k_floor, H), "metal", band)):
            if y1 - y0 < .05:
                continue
            A, B = ring_fn(y0), ring_fn(y1)
            secs = [[np.array([p[0], y0, p[1]]) for p in A], [np.array([p[0], y1, p[1]]) for p in B]]
            LK.loft(m, mat, secs, col, .9, cap_top=False)
        y += k_floor


def sail_twins(m, poly, H=150.0):
    """two towers side by side, each a curved blue glass sail facing the sea, with white spines rising to points"""
    c, d, n, L, W = frame_of(poly)
    wt = L / 2 - 2.5
    for sgn in (-1, 1):
        cc = c + d * sgn * (wt / 2 + 1.6)
        back = cc - n * W * .42
        def ring(y, cc=cc, back=back):
            k = 14
            pts = [back - d * wt / 2, back + d * wt / 2]
            for i in range(1, k):                                   # curved front: a bulging arc
                t = i / k
                u = wt / 2 - wt * t
                bulge = W * .84 + W * .16 * math.sin(math.pi * t)
                lean = -2.5 * (y / H) ** 2                             # the sail leans back a little at the top
                pts.append(back + d * u + n * (bulge + lean))
            return pts[:1] + pts[1:]
        floors(m, ring, H, lin(140, 190, 236), lin(200, 220, 236))
        top = ring(H)
        LK.loft(m, "metal", [[np.array([p[0], H, p[1]]) for p in top], [np.array([p[0], H + 1.2, p[1]]) for p in top]], lin(236, 238, 240), .9)
        for side in (-1, 1):                                          # white spines up the two edges, ending in points
            base = back + d * side * wt / 2 + n * W * .45
            LK.blade(m, "cwhite", base, n, W * .9, 1.6, W * .5, 1.1, H + 4, 16 if side == sgn else 7, lin(250, 250, 250), .9, steps=10)
        bk = K.Frame(m, back + d * wt / 2, back - d * wt / 2, -n, 0)  # white back with narrow window slots
        bk.rect("cwhite", 0, bk.L, 0, H, 0, lin(250, 250, 250), .85)
        for u in np.arange(1.5, bk.L - 1, 3.0):
            bk.rect("glass", u, u + .9, 8, H - 4, .02, lin(150, 190, 230), 1)


def blade_tower(m, poly, H=118.0):
    """glass blocks either side of a tall white concave blade that rises well above the roof to a point"""
    c, d, n, L, W = frame_of(poly)
    box = [c - d * L * .45 - n * W * .45, c + d * L * .45 - n * W * .45, c + d * L * .45 + n * W * .45, c - d * L * .45 + n * W * .45]
    floors(m, lambda y: box, H, lin(110, 170, 230), lin(190, 210, 230))
    from shapely.geometry import Polygon as Pg
    cap(m, "roof", Pg(box), H, lin(200, 200, 196), .7)
    LK.blade(m, "cwhite", c + n * W * .47, d, L * .42, 4.0, 1.2, 2.0, H + 6, 24, lin(252, 252, 252), .9, steps=12)
    LK.blade(m, "cwhite", c - n * W * .47, d, L * .3, 3.0, 1.0, 1.6, H + 2, 10, lin(252, 252, 252), .9, steps=8)
    f = K.Frame(m, c - d * L * .5 - n * W * .5, c + d * L * .5 - n * W * .5, -n, 0)
    f.box("cwhite", -1, f.L + 1, 0, 9, 0, 2, lin(250, 250, 250), .85, back=True)


def mall_podium(m, poly, H, seed, roads_u, plaza_inst):
    """the white mall: square-panel grid, lit shops under white sail shades, big arch with a glowing vault, sign band"""
    r = random.Random(seed)
    es = edges(poly)
    main = max(es, key=lambda e: e[3] * (2 if roads_u.distance(Point(*((e[0] + e[1]) / 2))) < 30 else 1))
    W_ = lin(248, 248, 246)
    for a, b, n, L in es:
        f = K.Frame(m, a, b, n, seed)
        f.rect("glass", 0, L, 0, 6.0, 0, lin(150, 170, 180), 1)
        for u in np.arange(0, L - 5.9, 6.0):
            f.box("cwhite", u, u + .5, 0, 6.0, 0, .35, W_, .9)
            f.rect("glow", u + .5, u + 6, .2, 5.8, -4.0, lin(*r.choice(((250, 236, 214), (236, 240, 246), (252, 226, 200)))), 1)
            f.box("glow", u + 1, u + 5.5, 5.4, 5.5, -3.5, -.6, lin(255, 250, 240), 1)
            for k in range(r.randint(1, 3)):
                x = u + r.uniform(1, 4.8)
                f.box("metal", x, x + r.uniform(.5, 1.2), 0, r.uniform(1.2, 2.2), -r.uniform(1.4, 3.0), -r.uniform(.8, 1.3), lin(*r.choice(((40, 40, 44), (200, 60, 60), (230, 230, 226), (60, 90, 140)))), .8)
            if L > 12:                                                       # white triangular sail shade over the shop
                p0, p1, p2 = f.P(u + .3, 6.3, .1), f.P(u + 5.9, 6.3, .1), f.P(u + 3.1, 4.4, 3.4)
                nn = np.cross(p1 - p0, p2 - p0); nn = nn / (np.linalg.norm(nn) + 1e-9)
                m.tri("cwhite", [p0, p1, p2], nn, [(0, 0), (1, 0), (.5, 1)], lin(252, 252, 250), .95, 0)          # both faces: thin sail
                m.tri("cwhite", [p0, p2, p1], -nn, [(0, 0), (.5, 1), (1, 0)], lin(240, 240, 238), .95, 0)
        f.rect("cwhite", 0, L, 6.0, H, 0, W_, .9)
        for u in np.arange(0, L, 2.4):                                       # square panel grid
            f.box("metal", u, u + .05, 6.0, H, 0, .03, lin(200, 200, 198), .9)
        for y in np.arange(6.0, H, 2.4):
            f.box("metal", 0, L, y, y + .05, 0, .03, lin(200, 200, 198), .9)
        f.box("cwhite", -.2, L + .2, H, H + 1.4, -.3, .3, W_, .9, back=True)
        if L > 20:                                                           # sign band: plain back-lit boxes (no brands)
            for u in np.arange(3, L - 10, 16):
                f.box("metal", u, u + 11, H - 4.4, H - 1.4, .03, .45, lin(26, 26, 28), .9)
                f.box("glow", u + 1.2, u + 9.8, H - 3.5, H - 2.3, .45, .47, lin(*r.choice(((255, 255, 255), (250, 210, 120), (190, 220, 255)))), 1)
        if a is main[0]:                                                     # the arch entrance with its glowing vault
            uc = L / 2
            ENTRANCE.update(p=f.P(uc, 0, 0)[[0, 2]], n=np.array(n, float), d=np.array(f.d[[0, 2]], float))
            for u0_, u1_ in ((uc - 9.5, uc - 9.2), (uc + 9.2, uc + 9.5)):      # entrance block: sides + top, open front
                f.box("cwhite", u0_, u1_, 0, H + 3, 0, 3.0, W_, .9)
            f.box("cwhite", uc - 9.5, uc + 9.5, H + 2.6, H + 3, 0, 3.0, W_, .9)
            g = K.Frame(m, f.P(uc - 9.5, 0, 3.0)[[0, 2]], f.P(uc + 9.5, 0, 3.0)[[0, 2]], f.n[[0, 2]], seed)
            g.wall("cwhite", 0, 19, 0, H + 3, [(3.0, 16.0, 0, 8.0, 1)], W_, 0, .9)
            for k in range(24):                                              # arch rim, a little proud
                t0, t1 = math.pi * k / 24, math.pi * (k + 1) / 24
                g.rod("metal", (9.5 - 6.7 * math.cos(t0), 8.0 + 6.7 * math.sin(t0), .15), (9.5 - 6.7 * math.cos(t1), 8.0 + 6.7 * math.sin(t1), .15), .25, W_, .9)
            vc = g.P(9.5, 0, -1.0)
            LK.half_dome(m, "glow", vc[[0, 2]], -f.n[[0, 2]], 6.4, 8.0, lin(255, 214, 140), 1)   # warm coffered vault
            g.rect("glow", 3.2, 15.8, 0, 8.0, -7.0, lin(255, 232, 196), 1)
            g.rect("glass", 3.2, 15.8, 0, 4.2, -6.5, lin(200, 210, 214), 1)
            g.box("metal", 4.5, 14.5, 9.0, 10.6, 0, .4, lin(30, 30, 32), .9)                        # name board (blank, lit edge)
            g.box("glow", 4.8, 14.2, 9.3, 10.3, .4, .42, lin(255, 250, 240), 1)
            # forecourt: palms in round planters with lit trunks, bollards
            for i_ in range(-3, 4):
                for j_ in (8.0, 15.0, 22.0):
                    if i_ == 0 and j_ < 16:
                        continue
                    pc = f.P(uc + i_ * 7.0, 0, j_)
                    if roads_u.buffer(2).contains(Point(pc[0], pc[2])):
                        continue
                    LK.arc_band(m, "cwhite", (pc[0], pc[2]), 1.1, 1.4, 0, 2 * math.pi, .2, .7, W_, .9, k=20)
                    LK.disc(m, "lawn", (pc[0], pc[2]), 1.15, .62, lin(90, 110, 60), .8, k=20)
                    for q in range(26):                                       # fairy lights wound up the trunk
                        t0, t1 = q * .55, (q + 1) * .55
                        A = pc + np.array([.3 * math.cos(t0), .7 + q * .13, .3 * math.sin(t0)])
                        B = pc + np.array([.3 * math.cos(t1), .7 + (q + 1) * .13, .3 * math.sin(t1)])
                        tube(m, "glow", A, B, .025, .025, lin(255, 230, 170), 1, 0, 3)
                    plaza_inst.append((pc[0], pc[2]))
            for i_ in np.arange(-24, 25, 3.0):
                bp = f.P(uc + i_, 0, 27.5)
                if not roads_u.buffer(1).contains(Point(bp[0], bp[2])):
                    tube(m, "metal", bp, bp + UP * .9, .09, .09, lin(40, 40, 42), .8, 0, 8)
                    tube(m, "glow", bp + UP * .9, bp + UP * 1.0, .095, .095, lin(255, 240, 220), 1, 0, 8)
    cap(m, "roof", poly, H, lin(186, 184, 178), .6)


# ------------------------------------------------------------------ build
meshes = {}
PAV = [None]
roofs = []
plaza_palms = []
ENTRANCE = {}
roads_u = unary_union([L.buffer(h) for L, h, *_ in roads])
for i, B in enumerate(blds):
    m = K.Mesh()
    p, lv, nm = B["poly"], B["levels"], B["name"]
    if "Mall" in nm:
        mall_podium(m, p, 24.0, i, roads_u, plaza_palms)
        kind = "mall"
    elif nm == "Habour Front":
        sail_twins(m, p, 150.0)
        kind = "sailtowers"
    elif nm == "Dolmen Executive Tower":
        blade_tower(m, p, 118.0)
        kind = "bladetower"
    elif lv and lv >= 13 or B["kind"] == "commercial" and p.area > 1500:
        H = {"Habour Front": 150.0, "Dolmen Executive Tower": 118.0}.get(nm, (lv or 28) * FLOOR + 8)
        glass_tower(m, p, H, i, rng.choice(((120, 170, 180), (110, 150, 176), (140, 176, 170))))
        kind = "tower"
    else:
        Hb = apartments(m, p, lv or rng.choice((3, 4, 4, 5, 6)), i, roads_u)
        kind = "block"
        roofs.append((p, Hb, m))
    meshes[f"{PREFIX}B{i:03d}_{kind}"] = m
    px = K.Mesh()
    cap(px, "concrete", p.buffer(-.8), 1.0, lin(150, 150, 150))
    meshes[f"{PREFIX}Proxy_{i:03d}"] = px

# ------------------------------------------------------------------ ground: roads, kerbed footpaths, parking, sand, plaza
gnd = K.Mesh()
inner = area.buffer(20)
road_poly = roads_u.intersection(inner)
park_poly = unary_union(parks).intersection(inner).difference(road_poly) if parks else Polygon()
if ENTRANCE:                                            # the forecourt in front of the arch is a plaza, not parking
    park_poly = park_poly.difference(Point(*(ENTRANCE["p"] + ENTRANCE["n"] * 12)).buffer(30))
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
                inst.append(dict(glb=str(ROOT / "build/hero/nature/NT_Palm.glb"), e=b[0] + O[0], s=b[1] + O[1], y=.2, yaw=rng.uniform(0, 360), scale=rng.uniform(8.0, 11.0), kind="palm"))
            if (int(s) // 14) % 2 == 0:                                  # double-arm street lamp
                B3 = np.array([b[0] - t[0] * 3, .2, b[1] - t[1] * 3])
                tube(poles, "metal", B3, B3 + UP * 10, .11, .07, lin(160, 162, 160), .5, 0, 8)
                for sg in (1, -1):
                    tip = B3 + UP * 10 + np.array([n[0], 0, n[1]]) * sg * 2.2
                    tube(poles, "metal", B3 + UP * 9.6, tip, .045, .045, lin(160, 162, 160), .5, 0, 6)
                    fh = K.Frame(poles, tip[[0, 2]] - t * .3, tip[[0, 2]] + t * .3, np.array([n[0], n[1]]) * sg, 0)
                    fh.box("metal", 0, .6, 9.85, 10.05, -.3, .3, lin(70, 72, 72), .6, back=True)
                    fh.box("glow", .05, .55, 9.84, 9.85, -.25, .25, lin(255, 240, 210), 1, back=True)
                if (int(s) // 28) % 2 == 0:                                                    # festival / brand banners on the lamp
                    BB.pole_banners(poles, (B3[0], B3[2]), t, H=4.5, k=int(s) % N_ADS_)
        s += rng.uniform(11, 15)
for x, z in plaza_palms:
    inst.append(dict(glb=str(ROOT / "build/hero/nature/NT_Palm.glb"), e=x + O[0], s=z + O[1], y=.6, yaw=rng.uniform(0, 360), scale=rng.uniform(7.5, 9.0), kind="palm"))
# billboards: unipoles along the main roads, a gantry over the widest road, rooftop frames on a few blocks
bb = K.Mesh()
kk, used, faces = 0, [], []
for L, h, hw, nm in roads:
    if hw not in ("primary", "secondary") or L.length < 60:
        continue
    for s_ in np.arange(30, L.length - 20, 75):
        p = L.interpolate(s_); q = L.interpolate(min(s_ + 1, L.length))
        t = np.array([q.x - p.x, q.y - p.y]); t /= np.linalg.norm(t) + 1e-9
        n = np.array([-t[1], t[0]])
        b = np.array([p.x, p.y]) + n * (h + 4.5)
        if not inner.contains(Point(*b)) or roads_u.buffer(1).contains(Point(*b)) or any(B["poly"].buffer(7).contains(Point(*b)) for B in blds) \
                or any(np.linalg.norm(b - u) < 45 for u in used):
            continue
        if kk == 0:                                           # the one 3P party billboard (2:1), the back shows an ad
            BB.unipole(bb, b, t, W=9.0, Hp=4.5, k_front=BB.PARTY_3P, k_back=3)
        else:
            BB.unipole(bb, b, t, k_front=kk % N_ADS_, k_back=(kk + 3) % N_ADS_, vee=40 if kk % 2 else 0)
        used.append(b); faces.append((b, t)); kk += 1
prim = max([r for r in roads if r[2] == "primary"], key=lambda r: r[0].length, default=None)
if prim:
    L, h = prim[0], prim[1]
    p = L.interpolate(L.length * .4); q = L.interpolate(L.length * .4 + 1)
    t = np.array([q.x - p.x, q.y - p.y]); t /= np.linalg.norm(t); n = np.array([-t[1], t[0]])
    BB.gantry(bb, np.array([p.x, p.y]) - n * (h + .8), np.array([p.x, p.y]) + n * (h + .8), k_front=4, k_back=5)
for p_, Hb, m_ in sorted(roofs, key=lambda r: -r[0].area)[:5]:
    c = np.array(p_.representative_point().coords[0])
    near = min(roads, key=lambda r: r[0].distance(Point(*c)))[0]
    pr = near.interpolate(near.project(Point(*c)))
    dvec = np.array([pr.x - c[0], pr.y - c[1]]); dvec /= np.linalg.norm(dvec) + 1e-9
    if p_.buffer(-1).contains(Point(*(c + np.array([-dvec[1], dvec[0]]) * 5))) and p_.buffer(-1).contains(Point(*(c - np.array([-dvec[1], dvec[0]]) * 5))):
        BB.rooftop(m_, c, dvec, Hb + .9, k=kk % N_ADS_); kk += 1
for p_, Hb, m_ in sorted([r for r in roofs if r[1] > 18], key=lambda r: -r[1])[:2]:          # vinyl wraps on the tallest blocks
    es_ = [e for e in edges(p_) if e[3] > 10]
    if es_:
        a, b, n, L_ = min(es_, key=lambda e: roads_u.distance(Point(*((e[0] + e[1]) / 2))))
        BB.wrap(m_, a + (b - a) / L_ * 1.0, b - (b - a) / L_ * 1.0, n, 6.0, Hb - 2.5, kk % N_ADS_); kk += 1
if ENTRANCE:                                                                                  # LED screen at the forecourt edge
    ep, en, ed = ENTRANCE["p"], ENTRANCE["n"], ENTRANCE["d"]
    spot = ep + en * 27 + ed * 18
    if not roads_u.buffer(1).contains(Point(*spot)):
        BB.led(bb, spot, en, k=1)
sig = K.Mesh()
juncs = TK.find_junctions([(L, h, hw) for L, h, hw, nm in roads], inner)
for J, legs in juncs:
    TK.junction(sig, J, legs, rng)
print(len(juncs), "signalled junctions")
meshes[f"{PREFIX}Signals"] = sig
# ---- street props
if ENTRANCE:                                             # forecourt: benches, water coolers, dustbins, planters
    ep, en, ed = ENTRANCE["p"], ENTRANCE["n"], ENTRANCE["d"]
    for j in (-1, 1):
        for k in (11.0, 18.0, 25.0):
            c = ep + en * k + ed * j * 12.5
            if not roads_u.buffer(1).contains(Point(*c)):
                PP.put(inst, "cl-bench", O, c, -ed * j, ground=.2)
        PP.put(inst, "cl-water-cooler", O, ep + en * 5.5 + ed * j * 11.0, en, ground=.2)
        PP.put(inst, "cl-dustbin", O, ep + en * 6.0 + ed * j * 9.5, en, ground=.2)
        for k in (8.0, 15.0, 22.0):
            c = ep + en * k + ed * j * 15.0
            if not roads_u.buffer(1).contains(Point(*c)):
                PP.put(inst, "cl-planter", O, c, en, ground=.2, extra=1.2)
    for j in (-1, 1):                                    # barriers stacked at the drop-off
        PP.put(inst, "cl-barrier", O, ep + en * 30 + ed * j * 4.0, ed, ground=.2)
nk = 0
for L, h, hw, nm in roads:                               # kiosks on the main roads' footpaths
    if hw != "primary" or nk >= 3 or L.length < 80:
        continue
    p = L.interpolate(L.length * .35); q = L.interpolate(L.length * .35 + 1)
    t = np.array([q.x - p.x, q.y - p.y]); t /= np.linalg.norm(t); n = np.array([-t[1], t[0]])
    for sgn in (1, -1):
        c = np.array([p.x, p.y]) + n * sgn * (h + 2.6)
        if inner.contains(Point(*c)) and not roads_u.buffer(.8).contains(Point(*c)) and not any(B["poly"].buffer(1).contains(Point(*c)) for B in blds):
            PP.put(inst, "cl-kiosk", O, c, -n * sgn, ground=.2); nk += 1
            PP.put(inst, "cl-dustbin", O, c + t * 1.6, -n * sgn, ground=.2)
            break
for J, legs in juncs:                                    # street signs at junction corners
    v, h = legs[0]
    v = np.asarray(v); n = np.array([-v[1], v[0]])
    c = J + v * (h + 4) - n * (h + 2.0)
    if not roads_u.contains(Point(*c)):
        PP.put(inst, "cl-street-sign", O, c, v, ground=.2)
sandp = [g for g in (unary_union(sand).intersection(inner).geoms if sand and hasattr(unary_union(sand).intersection(inner), "geoms") else ([unary_union(sand).intersection(inner)] if sand else []))]
if sandp and False:                                      # pavilion skipped (owner, 2 Dec)
    g = max(sandp, key=lambda q: q.area)
    c = np.array(g.representative_point().coords[0])
    near = min(roads, key=lambda r: r[0].distance(Point(*c)))[0]
    pr = near.interpolate(near.project(Point(*c)))
    PP.put(inst, "cl-pavilion", O, c, np.array([pr.x - c[0], pr.y - c[1]]), ground=.12)
    PAV[0] = c
print(sum(1 for i in inst if i["kind"] == "prop"), "props")
inst[:] = [it for it in inst if it["kind"] != "palm" or all(np.hypot(it["e"] - O[0] - u[0], it["s"] - O[1] - u[1]) > 9 for u in used)]   # palms keep clear of billboards
meshes[f"{PREFIX}Billboards"] = bb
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
if ENTRANCE:                                     # shots look at the arch entrance from the forecourt
    ep, en, ed = ENTRANCE["p"], ENTRANCE["n"], ENTRANCE["d"]
    base = ep + en * 40
    line = [[float(base[0] + ed[0] * k + O[0]), float(base[1] + ed[1] * k + O[1])] for k in np.linspace(-120, 120, 25)]
    sg = 1 if (ed[1] * en[0] - ed[0] * en[1]) > 0 else -1                 # which side of the line the mall is on (preview's frame)
    ent_shots = {"entrance": [120, -sg * 4, 1.7, .1, sg * 40, 7, 22], "forecourt": [105, sg * 6, 1.7, 18, sg * 40, 10, 18],
                 "approach": [120, -sg * 25, 2.0, .1, sg * 40, 20, 24]}
else:
    line = [[float(pa.x + side[0] * k + O[0]), float(pa.y + side[1] * k + O[1])] for k in np.linspace(-120, 120, 25)]
    ent_shots = {}
tw = json.loads((ROOT / "build/hero/towers/layout.json").read_text())["towers"]
layout = dict(origin=O.tolist(), half=5.6, prefix=PREFIX, meshes=sorted(meshes), clear=[W_(B["poly"].buffer(1)) for B in blds], corridor=W_(area),
              line=line, lots=[], extras=[], originals=[W_(B["poly"]) for B in blds], instances=inst,
              no_collision=[f"{PREFIX}Poles", f"{PREFIX}Signals"], proxy_prefix=f"{PREFIX}Proxy", remove_setpieces=[],
              shots={"front": [120, 24, 1.7, 10, -30, 14, 22], "road": [30, 2, 1.7, 80, 0, 8, 24], "drone": [60, 170, 110, 70, -90, 10, 22],
                     "plaza": [100, 9, 1.7, 30, -35, 9, 20], **ent_shots},
              preview_towers=[dict(glb=str(ROOT / f"build/hero/towers/{t['mesh']}.glb"), e=t["e"], s=t["s"], yaw=t["yaw"]) for t in tw if t["mesh"] == "TW_Icon"])
cams = []
if juncs:                                                   # look at a signalled junction from street level and from above
    J = juncs[0][0]
    cams.append(dict(name="junction", pos=[J[0] + O[0] - 30, J[1] + O[1] - 22, 2.0], target=[J[0] + O[0], J[1] + O[1], 3.0], lens=22))
    cams.append(dict(name="junction_air", pos=[J[0] + O[0] - 60, J[1] + O[1] - 60, 45], target=[J[0] + O[0], J[1] + O[1], 0], lens=24))
for i, (u, t_) in enumerate(faces[:2]):
    cams.append(dict(name=f"billboard{i}", pos=[u[0] + t_[0] * 30 + t_[1] * 6 + O[0], u[1] + t_[1] * 30 - t_[0] * 6 + O[1], 3.0], target=[u[0] + O[0], u[1] + O[1], 12.5], lens=26))
if PAV[0] is not None:
    cams.append(dict(name="pavilion", pos=[PAV[0][0] + O[0] + 18, PAV[0][1] + O[1] - 20, 4.0], target=[PAV[0][0] + O[0], PAV[0][1] + O[1], 4.0], lens=26))
if ENTRANCE:
    fc = ENTRANCE["p"] + ENTRANCE["n"] * 32 + ENTRANCE["d"] * 6
    cams.append(dict(name="props_forecourt", pos=[fc[0] + O[0], fc[1] + O[1], 1.7], target=[ENTRANCE["p"][0] + O[0], ENTRANCE["p"][1] + O[1], 2.5], lens=22))
layout["cams"] = cams
(OUT / "layout.json").write_text(json.dumps(layout, default=float))
print(f"{len(meshes)} meshes, {tot:,} triangles, {len(inst)} palms ->", OUT)
