"""Front-row buildings along a hero flyover, built with the Burns Road kit (kit.facade: shop fronts, recessed windows,
balconies, AC units, laundry, signs, roof tanks) on the real OSM footprints, cut back so nothing stands on the deck.
Used by flyovers.py:   houses(lines, decks, district, origin) -> ({bin name: kit.Mesh}, [original outlines])
Data (c) OpenStreetMap contributors (ODbL)."""
import json
import random
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
import mapbox_earcut as earcut

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
import kit as K  # noqa: E402

FRONT = 26.0        # buildings closer than this to the flyover line are rebuilt
CLEAR = 2.6         # gap kept between a building and the deck edge
DECK = 0.30         # pavement height at the shop fronts


def triangulate(poly):
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    v = np.concatenate(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    return v, np.asarray(earcut.triangulate_float64(v, ends)).reshape(-1, 3)


def flat(m, mat, poly, y, col=(1, 1, 1), a=1.0):
    x0, y0, x1, y1 = poly.bounds
    cells = [poly.intersection(box(x, z, x + 12, z + 12)) for x in np.arange(x0, x1, 12) for z in np.arange(y0, y1, 12)] if x1 - x0 + y1 - y0 > 40 else [poly]
    for g in [q for c in cells for q in (c.geoms if hasattr(c, "geoms") else [c])]:
        if g.geom_type != "Polygon" or g.area < .02:
            continue
        g = g.buffer(0)
        if g.geom_type != "Polygon":
            g = max(g.geoms, key=lambda q: q.area)
        v, t = triangulate(g)
        for i in t:
            m.tri(mat, [(v[k][0], y, v[k][1]) for k in i], np.array([0, 1.0, 0]), [(v[k][0], v[k][1]) for k in i], col, a)


def outward(a, b):
    d = np.subtract(b, a)
    L = np.hypot(*d)
    return d / L, np.array([d[1], -d[0]]) / L, L


def prism(m, poly, top, st, rng, seed, front_edges, allp):
    """side / back walls (plain facades where they can be seen, party walls otherwise) and the roof"""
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
            K.facade(f, rng, st2, fl, DECK, [], detail=False)
        else:
            bm, bc = rng.choice((("wcream", (236, 230, 220)), ("wconc", (255, 252, 246)), ("plasterold", (176, 166, 150)), ("wcream", (214, 206, 194))))
            f.rect(bm, 0, L, 2.9, top, 0, K.lin(*bc), .75)
            f.rect("wbase", 0, L, 0, 2.9, 0, (1, 1, 1), .85)
            if open_side:
                rp_ = random.Random(int(seed * 1e6))
                for _ in range(int(L * 1.2)):
                    ww = rp_.uniform(.35, .6)
                    K.decal(f, rp_, rp_.choice(K.POSTER), rp_.uniform(.4, max(.5, L - .4)), rp_.uniform(.9, 2.2), ww, ww * 1.3)
            f.box("concrete", 0, L, top, top + .75, -.2, 0, K.lin(150, 142, 130), .6, back=True)
    flat(m, "roof", poly, top + .02, (1, 1, 1), .85)
    K.roof_clutter(m, rng, poly, top, seed)


def osm_buildings(district):
    w = json.loads((ROOT / "build/unreal/world.json").read_text())
    D = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"][district]
    ox, oz = w["origin"]["east"], w["origin"]["south"]; g = C.Grid(C.load_config())
    out = []
    for f in (f"karachi-{district}.json",):
        for el in json.loads((ROOT / "data/osm" / f).read_text())["elements"]:
            t = el.get("tags", {})
            if el["type"] != "way" or "geometry" not in el or "building" not in t or t["building"] == "no" or len(el["geometry"]) < 4:
                continue
            pts = []
            for p in el["geometry"]:
                e, n = g.en(p["lon"], p["lat"]); pts.append((e - ox + D[0], -n - oz + D[1]))
            p = Polygon(pts).buffer(0)
            if p.area > 20:
                out.append(p)
    return out


SHOP_INSTANCES = []


def houses(lines, decks, district, origin, seed=3):
    """lines: flyover centrelines (world e, s); decks: deck polygons (world). Returns meshes by bin, original outlines."""
    O = np.asarray(origin, float)
    road = unary_union([LineString(l) for l in lines])
    deck = unary_union(decks).buffer(CLEAR)
    zone = road.buffer(FRONT)
    polys = [p for p in osm_buildings(district) if p.intersects(zone)]
    from shapely.affinity import translate
    K.ROOF_AVOID = translate(unary_union(decks), -O[0], -O[1]).buffer(2.0)   # roof tanks / dishes stay clear of the decks
    K.SHOP_PROPS = []                                                         # open shops get the real 3D props (shop_props.py)
    allp = unary_union(polys)
    rng0 = random.Random(seed)
    order, last, pool = list(range(len(K.STYLES))), -1, []
    bins, originals, nlots = {}, [], 0
    for bi, p in enumerate(polys):
        originals.append([[round(x, 2), round(y, 2)] for x, y in p.exterior.coords])
        q = p.difference(deck).simplify(.6)
        for blk in (q.geoms if q.geom_type == "MultiPolygon" else [q]):
            if blk.geom_type != "Polygon" or blk.area < 30 or blk.buffer(-2.2).is_empty:   # no thin slivers left by the deck cut
                continue
            blk = Polygon(np.asarray(blk.exterior.coords) - O)   # local coordinates
            c = list(blk.exterior.coords)
            rng = random.Random(seed * 1000 + bi)
            fronts = []
            for a, b in zip(c[:-1], c[1:]):
                d, n, L = outward(a, b)
                mid = (np.array(a) + b) / 2
                if blk.contains(Point(*(mid + n * .05))):
                    n = -n
                wm = Point(*(mid + O))
                pr = road.interpolate(road.project(wm)) if road.geom_type == "LineString" else min(
                    (g.interpolate(g.project(wm)) for g in road.geoms), key=lambda r: r.distance(wm))
                to = np.array([pr.x, pr.y]) - O - mid
                dist = np.hypot(*to)
                if L < 3 or dist > FRONT + 6 or (n @ to) / max(dist, .1) < .5:
                    continue
                k = max(1, round(L / rng.uniform(9.5, 13.5)))
                cuts = [0] + sorted(L * (i + rng.uniform(-.18, .18)) / k for i in range(1, k)) + [L]
                for u0, u1 in zip(cuts[:-1], cuts[1:]):
                    p0, p1 = np.array(a) + d * u0, np.array(a) + d * u1
                    lot = Polygon([p0, p1, p1 - n * rng.uniform(8, 11), p0 - n * rng.uniform(8, 11)]).intersection(blk)
                    if lot.geom_type != "Polygon":
                        lot = max(lot.geoms, key=lambda g: g.area) if hasattr(lot, "geoms") else lot
                    if lot.is_empty or lot.area < 8:
                        continue
                    fronts.append((p0, p1, n, lot))
            cx, cz = blk.centroid.x + O[0], blk.centroid.y + O[1]
            m = bins.setdefault((int(cx // 160), int(cz // 160)), K.Mesh())
            allp_loc = unary_union([Polygon(np.asarray(x.exterior.coords) - O) for x in polys if x.distance(p) < 3])
            covered = []
            for p0, p1, n, lot in fronts:
                lot2 = lot.difference(unary_union(covered)) if covered else lot
                lot2 = max(lot2.geoms, key=lambda g: g.area) if lot2.geom_type == "MultiPolygon" else lot2
                covered.append(lot)
                w_ = float(np.hypot(*(p1 - p0)))
                choices = [i for i in order if i != last]
                if w_ < 6:
                    choices = [i for i in choices if K.STYLES[i]["parapet"] != "gable"] or choices
                si = rng.choice(choices); last = si; order.remove(si)
                if len(order) < 4:
                    order = list(range(len(K.STYLES)))
                st = dict(K.STYLES[si])
                j = rng.uniform(.88, 1.1)
                st["wall"] = tuple(min(x * j, 1) for x in st["wall"])
                floors = rng.randint(max(2, st["floors"][0]), max(3, st["floors"][1]) + 1)
                sd = rng.random()
                if len(pool) < 12:
                    pool = list(range(48)); rng0.shuffle(pool)
                top = K.facade(K.Frame(m, p0, p1, n, sd), rng, st, floors, DECK, pool)
                if not (lot2.is_empty or lot2.area < 6):
                    prism(m, Polygon(lot2.exterior), top, st, rng, sd, [(p0, p1)], allp_loc)
                nlots += 1
            core = blk.difference(unary_union([l.buffer(.02) for *_, l in fronts])) if fronts else blk
            for g in (core.geoms if hasattr(core, "geoms") else [core]):
                g = g.buffer(-.02)
                if g.geom_type == "Polygon" and g.area > 12:
                    st = dict(rng.choice(K.STYLES))
                    prism(m, Polygon(g.simplify(.3).exterior), K.G_H + rng.randint(2, 4) * K.F_H, st, rng, rng.random(), [], allp_loc)
    # nothing may reach over a deck: awnings, laundry, sunshades and signs that stick out past the cut are trimmed
    import shapely
    keep_out = unary_union(decks).buffer(1.5)
    cut = 0
    for m in bins.values():
        for store in (m.q, m.t):
            for mat in list(store):
                items = store[mat]
                cen = np.array([np.asarray(it[0]).mean(0) for it in items])
                bad = shapely.contains_xy(keep_out, cen[:, 0] + O[0], cen[:, 2] + O[1])
                cut += int(bad.sum())
                store[mat] = [it for it, b in zip(items, bad) if not b]
    global SHOP_INSTANCES
    import shop_props
    SHOP_INSTANCES = shop_props.instances(K.SHOP_PROPS, O, avoid=K.ROOF_AVOID.buffer(-.5))
    print(f"[houses] {len(SHOP_INSTANCES)} shop props ({len(K.SHOP_PROPS) - len(SHOP_INSTANCES)} dropped by the decks)")
    K.ROOF_AVOID = K.SHOP_PROPS = None
    print(f"[houses] trimmed {cut} pieces reaching over the decks")
    print(f"[houses] {district}: {len(polys)} footprints by the flyovers, {nlots} shop-house fronts, {len(bins)} meshes, "
          f"{sum(m.ntris() for m in bins.values()):,} tris")
    return {f"{k[0]}_{k[1]}".replace("-", "m"): m for k, m in bins.items()}, originals
