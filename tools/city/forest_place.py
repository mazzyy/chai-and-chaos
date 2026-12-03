"""Karachi thorn forest (mesquite / kikar scrub woodland) on the real OSM scrub and wood land of the built regions
(natural=scrub / heath / wood, landuse=forest), Clifton excluded (other work). Offline only, changes no map file.
Keeps clear of roads, rail, buildings, runways / taxiways / aprons, hero corridors and places of worship.
Planting (per polygon, clumped like real Prosopis thickets):
  thickets   cluster centres every ~550 m2: 2-6 mesquite / searsia thickets / shrubs within 3-8 m
  kikar      scattered single trees (~1 per 900 m2), a few neem near the edges
  understorey shrubs ~1 / 70 m2, dry bushes ~1 / 45 m2, dry grass ~1 / 30 m2 (denser at the edges), deadwood, logs, rocks
-> build/city/forest/forest.json {"items": [[mesh, east, south, y, th, scale], ...], "zones": [[[e, s], ...], ...]}
   build/city/forest/ground/<chunk>_forest.glb   dusty earth over the scrub ground (MI_Hero_dust, uv in metres)
   tools/.venv/bin/python tools/city/forest_place.py"""
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
import dress_roads as DR  # noqa: E402
OUT = D.ROOT / "build" / "city" / "forest"
A = json.loads((OUT / "assets.json").read_text())
BY_ROLE = defaultdict(list)
for k, v in A.items():
    BY_ROLE[v["role"]].append(k)
SKIP = {"karachi-clifton"}
Y = 0.028                                   # above the scrub ground layer (0.02), below sand / grass / parks


def zones(W):
    """forest polygons (world metres) and the keep-out mask"""
    rng_ = D.rng_for("forest-zones")
    by_xz = {(c["x"], c["z"]): c for c in W.chunks.values()}
    raw, block = [], []
    for prov, city, reg in D.C.iter_regions(W.cfg):
        if reg.get("status") != "build" or reg.get("detail", "full") != "full" or reg["id"] in SKIP:
            continue
        F = D.BLD.load_region(D.C.OSM_DIR / f"{reg['id']}.json", W.grid, roads_only=False)
        L = D.BLD.Loader(W.grid)
        data = json.loads((D.C.OSM_DIR / f"{reg['id']}.json").read_text())
        for el in data["elements"]:
            t = el.get("tags", {})
            if not (t.get("natural") in ("scrub", "heath", "wood") or t.get("landuse") == "forest"):
                continue
            p = L.way_poly(el) if el["type"] == "way" else L.rel_poly(el)
            if p is None or p.area < 150:
                continue
            c = by_xz.get(W.grid.chunk_of(p.representative_point().x, p.representative_point().y))
            if c is None or set(c.get("regions", [])) & SKIP:
                continue
            raw.append((D.MK.A(W.geom_to_world(c, p.buffer(0))), reg["id"], t.get("natural") or t.get("landuse")))
            # keep-out geometry of the same chunk frame
        def tow(g, pt):
            c = by_xz.get(W.grid.chunk_of(pt.x, pt.y))
            return W.geom_to_world(c, g) if c is not None else None
        for ln, hw, w, ow in F["roads"].values():
            g = tow(ln.buffer(w / 2 + (2.5 if hw not in D.BLD.FOOT else .6) + 1.2), ln.interpolate(.5, normalized=True))
            if g is not None:
                block.append(g)
        for p, tg in F["buildings"].values():
            g = tow(p.buffer(2.5), p.representative_point())
            if g is not None:
                block.append(g)
        for ln in F["rails"].values():
            g = tow(ln.buffer(5), ln.interpolate(.5, normalized=True))
            if g is not None:
                block.append(g)
        for ln, ae, w in F["runways"].values():
            g = tow(ln.buffer(w / 2 + 45), ln.interpolate(.5, normalized=True))
            if g is not None:
                block.append(g)
        for k, (p, cls) in F["areas"].items() if isinstance(F["areas"], dict) else []:
            pass
    for f in (D.ROOT / "build" / "hero").glob("*/layout.json"):
        L_ = json.loads(f.read_text())
        for cor in (L_.get("corridors") or ([L_["corridor"]] if L_.get("corridor") else [])):
            if cor and len(cor) > 2:
                block.append(Polygon(cor).buffer(12))
    block.append(D.respect_zone(W).buffer(10))
    print(f"[forest] {len(raw)} scrub / wood polygons, {sum(p.area for p, _, _ in raw) / 1e4:.0f} ha before clearing; {len(block):,} keep-out shapes")
    return raw, block


def scatter(zone, rng, density, pts=None):
    """uniform random points inside zone at density per m2"""
    if zone.is_empty:
        return np.zeros((0, 2))
    x0, y0, x1, y1 = zone.bounds
    n = rng.poisson(zone.area * density * ((x1 - x0) * (y1 - y0) / max(zone.area, 1)))
    P = np.column_stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)])
    return P[shapely.contains_xy(zone, P[:, 0], P[:, 1])] if len(P) else P


def plant(zone, rng):
    """dense core (thickets every ~220 m2, kikar canopy) fading to open savanna at the edge (the outer 18 m)"""
    items, stat, litter = [], Counter(), []
    def put(role, p, scale=1.0):
        ms = BY_ROLE[role]
        m = ms[int(rng.integers(len(ms)))]
        items.append([m, round(float(p[0]), 2), round(float(p[1]), 2), Y, round(float(rng.uniform(0, 2 * math.pi)), 3), round(float(scale), 3)])
        stat[role] += 1
    edge = D.MK.A(zone.boundary.buffer(18).intersection(zone))
    core = D.MK.A(zone.buffer(-18))
    taken = []
    def free(p, r):
        return all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (r + rq) ** 2 * .55 for q, rq in taken[-600:])
    def tree(role, p, sc, rad):
        if zone.contains(Point(*p)) and free(p, rad * sc):
            put(role, p, sc)
            taken.append((p, rad * sc))
            litter.append((p, rad * sc * rng.uniform(1.0, 1.5)))
            return True
        return False
    for dens, area in ((1 / 220, core), (1 / 700, edge)):
        for c in scatter(area, rng, dens):
            for _ in range(int(rng.integers(3, 9))):
                r_, a_ = abs(rng.normal(0, 4.5)), rng.uniform(0, 2 * math.pi)
                p = c + r_ * np.array([math.cos(a_), math.sin(a_)])
                k = rng.random()
                if k < .4:
                    tree("mesquite", p, rng.uniform(1.1, 1.8), 2.0)
                elif k < .62:
                    tree("thicket", p, rng.uniform(.9, 1.4), 1.8)
                elif k < .76:
                    tree("kikar", p, rng.uniform(1.2, 1.9), 1.6)
                else:
                    tree("shrub", p, rng.uniform(.9, 1.6), .9)
    for dens, area in ((1 / 350, core), (1 / 1200, edge)):
        for p in scatter(area, rng, dens):
            tree("kikar", p, rng.uniform(1.3, 2.1), 1.8)
    for p in scatter(zone, rng, 1 / 2500):
        tree("neem", p, rng.uniform(1.2, 1.7), 2.5)
    for p in scatter(zone, rng, 1 / 60):
        if free(p, .5):
            put("shrub", p, rng.uniform(.8, 1.5))
    for p in scatter(zone, rng, 1 / 40):
        put("dryshrub", p, rng.uniform(1.0, 2.0))
    for c in np.concatenate([scatter(zone, rng, 1 / 300), scatter(edge, rng, 1 / 150)]):      # grass in patches
        for _ in range(int(rng.integers(6, 22))):
            p = c + rng.normal(0, 1.6, 2)
            put("drygrass", p, rng.uniform(2.4, 4.2))
    for p in scatter(zone, rng, 1 / 120):
        put("deadwood", p, rng.uniform(.9, 1.7))
    for p in scatter(zone, rng, 1 / 1800):
        if free(p, 2.2):
            put("log", p, rng.uniform(.8, 1.2))
    for p in scatter(zone, rng, 1 / 700):
        if free(p, 1.5):
            put("rock", p, rng.uniform(.5, 1.2))
    return items, stat, litter


def main():
    t0 = time.time()
    W = D.World()
    raw, block = zones(W)
    btree = shapely.STRtree(block)
    rng = np.random.default_rng(42)
    items, stat, zs, litters = [], Counter(), [], []
    per_region = Counter()
    for poly, reg, kind in raw:
        near = [block[i] for i in btree.query(poly)]
        z = D.MK.A(poly.difference(shapely.union_all(near))) if near else poly
        z = D.MK.A(z.buffer(-1.0).buffer(1.0))
        for part in getattr(z, "geoms", [z]):
            if part.geom_type != "Polygon" or part.area < 200:
                continue
            it, st, lit = plant(part, rng)
            litters += lit
            items += it
            stat.update(st)
            zs.append([[round(x, 2), round(y, 2)] for x, y in np.asarray(part.exterior.coords)])
            per_region[reg] += part.area
    # dusty ground over the planted land, one overlay per chunk
    gdir = OUT / "ground"
    gdir.mkdir(parents=True, exist_ok=True)
    for f in gdir.glob("*.glb"):
        f.unlink()
    zone_all = shapely.union_all([Polygon(z) for z in zs]) if zs else Polygon()
    tris = 0
    for c in W.chunks.values():
        cb = box(c["east"], c["south"], c["east"] + 400, c["south"] + 400)
        g = D.MK.A(zone_all.intersection(cb))
        if g.is_empty:
            continue
        ov = DR.Overlay(c)
        ov.poly("dust", g, Y, (226, 214, 190, 235))
        lr = np.random.default_rng(abs(hash(c["name"])) % 2 ** 31)
        for p, r in litters:                                   # leaf litter and shade-darkened earth under the crowns
            if cb.contains(Point(*p)):
                ov.blob("dust", p, r, Y + .003 + lr.uniform(0, .001), (226, 214, 190, int(lr.uniform(70, 130))), random_like(lr), 12, .3)
        tris += write_metres(ov, gdir / f"{c['name']}_forest.glb")
    # old map trees / palms / bushes / grass inside the forest (the forest replaces them): position keys (0.1 m)
    old = {}
    for k in ("tree", "palm", "bush", "grass"):
        rows = W.w["instances"].get(k, [])
        if rows:
            Aa = np.array([[r[0], r[1]] for r in rows])
            hit = shapely.contains_xy(zone_all, Aa[:, 0], Aa[:, 1])
            old[k] = [[round(r[0] * 10), round(r[1] * 10)] for r, h in zip(rows, hit) if h]
    grounds = sorted(f.stem for f in gdir.glob("*_forest.glb"))
    (OUT / "forest.json").write_text(json.dumps(dict(items=items, zones=zs, stats=dict(stat), remove=old, grounds=grounds), separators=(",", ":")))
    print("[forest] old map plants inside the forest:", {k: len(v) for k, v in old.items()})
    tt = sum(A[m]["tris"] for m, *_ in items)
    print(f"[forest] {sum(per_region.values()) / 1e4:.0f} ha planted ({ {k.replace('karachi-', ''): round(v / 1e4, 1) for k, v in per_region.items()} }), "
          f"{len(items):,} plants: {dict(stat)}; ground {tris:,} tris; {time.time() - t0:.0f}s")
    print(f"[forest] scanned triangles if all drawn at full detail: {tt / 1e9:.2f} billion (Nanite streams / culls them)")


def random_like(g):
    """Overlay.blob wants a random.Random-like object"""
    class R:
        def uniform(self, a, b):
            return float(g.uniform(a, b))
    return R()


def write_metres(ov, path):
    """Overlay.write with UVs in metres (M_Hero divides by its TileMetres) instead of 6 m units"""
    real = DR.Overlay.write
    prims = []
    for mat, pr in sorted(ov.p.items()):
        if not pr["n"]:
            continue
        pos = np.concatenate(pr["pos"]).astype(np.float32)
        idx = np.concatenate(pr["idx"]).astype(np.uint32)
        col = np.concatenate(pr["col"]).astype(np.uint8)
        nrm = np.tile(np.array([0, 1, 0], np.float32), (len(pos), 1))
        T = pos[idx]
        fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        flip = fn[:, 1] < 0
        idx[flip] = idx[flip][:, [0, 2, 1]]
        uv = ((pos[:, [0, 2]] + [ov.c["east"], ov.c["south"]]) % 1000).astype(np.float32)
        prims.append(dict(pos=pos, nrm=nrm, uv0=uv, col=col, idx=idx.ravel(), material=(mat, {})))
    if not prims:
        return 0
    w = D.E.GLBWriter()
    w.mesh(path.stem, prims)
    w.write(path)
    del real
    return sum(len(p["idx"]) // 3 for p in prims)


if __name__ == "__main__":
    main()
