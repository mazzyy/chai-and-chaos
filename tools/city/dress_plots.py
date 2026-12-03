"""Plots for the ordinary city (docs/city-roads-roadmap.md, C1-C4): every city block (ground between roads, pavements
and parks) is split between its buildings; then
  bungalows   compound wall round the plot (2.2 m, some with a grille on top), car + pedestrian gate on the road side,
              paved forecourt + driveway, lawn or packed earth behind, guard hut on big plots
  apartments  front wall with a wide gate on 35 % of plots that have no shops; open paved forecourt otherwise
  every plot  rubble, brick piles, cement bags and litter in the back and side strips
Overlay per chunk: overlay/<chunk>_plot.glb (paving / concrete / grass / dirt flats). Instances: plots.json.
Nothing on or next to places of worship.
  tools/.venv/bin/python tools/city/dress_plots.py [--only SM_Chunk_a,...]"""
import argparse
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
import dress_roads as DR  # noqa: E402
import walls as WL  # noqa: E402
FAM = WL.FAMILIES
WALL_PAINT = [((236, 232, 222), 5), ((224, 214, 196), 4), ((206, 200, 190), 3), ((244, 242, 236), 3), ((214, 196, 170), 2),
              ((196, 186, 172), 2), ((222, 208, 214), 1), ((206, 214, 204), 1), ((236, 222, 176), 1)]
GATE_COLS = 4
Y_EARTH, Y_LAWN, Y_PAVE = 0.018, 0.022, 0.028


def pick(rng, pal):
    t = rng.uniform(0, sum(w for _, w in pal))
    for c, w in pal:
        t -= w
        if t <= 0:
            return c
    return pal[-1][0]


def hexcol(c):
    return (c[0] << 16) | (c[1] << 8) | c[2]


def areas_of(c):
    """flat area layers of the chunk (parks, sand, parking, plazas...) in world metres: plots stay off them"""
    j, blob = D.E.read_glb(D.U / c["file"])
    off = np.array([c["east"], c["south"]])
    out = []
    for p in j["meshes"][0]["primitives"]:
        mat = j["materials"][p["material"]]["name"]
        if mat not in ("grass", "sand", "dirt", "concrete", "paving", "asphalt", "gravel"):
            continue
        P = D.E.accessor(j, blob, p["attributes"]["POSITION"]).astype(np.float64)
        I = D.E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        T = P[I]
        ok = (T[:, :, 1] > 0.01).all(1) & (T[:, :, 1] < 0.07).all(1) & (np.ptp(T[:, :, 1], axis=1) < 1e-4)
        if ok.any():
            out.append(shapely.polygons(T[ok][:, :, [0, 2]] + off))
    return shapely.union_all(np.concatenate(out), grid_size=0.01) if out else Polygon()


def split_block(block, polys):
    """Voronoi split of a block between building footprints (cells of their outline samples)"""
    if len(polys) == 1:
        return [block]
    pts, owner = [], []
    for k, p in enumerate(polys):
        ring = p.exterior if p.geom_type == "Polygon" else max(p.geoms, key=lambda q: q.area).exterior
        n = max(4, int(ring.length / 2.0))
        for i in range(n):
            q = ring.interpolate(i / n, normalized=True)
            pts.append((q.x, q.y)); owner.append(k)
    vor = shapely.voronoi_polygons(MultiPoint(pts), extend_to=block.buffer(5))
    tree = shapely.STRtree(shapely.points(pts))
    cells = [[] for _ in polys]
    for cell in vor.geoms:
        hit = tree.query(cell, predicate="contains")
        if len(hit):
            cells[owner[hit[0]]].append(cell)
    out = []
    for cs in cells:
        if not cs:
            out.append(Polygon()); continue
        try:
            g = shapely.union_all(cs)
        except shapely.errors.GEOSException:
            g = shapely.union_all([q.buffer(.01) for q in cs])
        try:
            out.append(D.MK.A(D.MK.A(g).intersection(block)))
        except shapely.errors.GEOSException:
            out.append(D.MK.A(D.MK.A(g).buffer(0).intersection(block.buffer(0))))
    return out


def runs_of(poly):
    """straight runs of a polygon's outer ring: [(a, b)]"""
    ring = np.asarray(poly.exterior.coords)
    out, start = [], 0
    for i in range(1, len(ring) - 1):
        d0, d1 = ring[i] - ring[i - 1], ring[i + 1] - ring[i]
        if np.linalg.norm(d0) < 1e-6 or np.linalg.norm(d1) < 1e-6:
            continue
        u0_, u1_ = d0 / np.linalg.norm(d0), d1 / np.linalg.norm(d1)
        if abs(u0_[0] * u1_[1] - u0_[1] * u1_[0]) > .17 or u0_ @ u1_ < 0:      # > ~10 deg turn: new run
            out.append((ring[start], ring[i])); start = i
    out.append((ring[start], ring[-1]))
    return [(a, b) for a, b in out if np.hypot(*(b - a)) > .5]


_HOUSES = None


def house_zone():
    """footprints of the map buildings that tools/city/house_place.py replaces with walled houses (world metres)"""
    global _HOUSES
    if _HOUSES is None:
        f = D.ROOT / "build" / "city" / "houses" / "place.json"
        polys = [Polygon(r[2]).buffer(0) for r in json.loads(f.read_text())["remove"]] if f.exists() else []
        _HOUSES = (shapely.STRtree(polys), polys) if polys else None
    return _HOUSES


def chunk_plots(W, c, cache):
    rng = D.rng_for("plots", c["name"])
    tar, kerbs, side = cache(c)
    cb = box(c["east"], c["south"], c["east"] + 400, c["south"] + 400)
    B = [b for b in WL.load(W.w, {c["name"]}).values() if b.poly is not None and b.poly.area > 8]
    if not B:
        return None, [], Counter()
    V = D.MK.A
    street = V(shapely.union_all([V(tar), V(side)], grid_size=.01)).buffer(.15)
    taken = V(shapely.union_all([street, V(areas_of(c)).buffer(.3), V(cache.respect)], grid_size=.01))
    ground = V(cb.difference(taken, grid_size=.01))
    foot = [V(b.poly.buffer(0)) for b in B]
    ftree = shapely.STRtree(foot)
    allfoot = V(shapely.union_all(foot, grid_size=.01))
    ov = DR.Overlay(c)
    items, stat = [], Counter()
    for block in getattr(ground, "geoms", [ground]):
        if block.geom_type != "Polygon" or block.area < 30:
            continue
        ks = [k for k in ftree.query(block) if foot[k].intersection(block).area > .5 * foot[k].area]
        if not ks:
            if block.area > 60 and rng.random() < .5:               # empty lot: rubble and litter
                for _ in range(min(6, int(block.area / 400) + 1)):
                    q = rand_in(block.buffer(-1), rng)
                    if q is not None:
                        items.append(D.item(f"DK_Rubble{rng.randint(0, 3)}" if rng.random() < .6 else f"DK_Litter{rng.randint(0, 1)}", q[0], q[1], 0, (math.cos(rng.uniform(0, 6.3)), math.sin(rng.uniform(0, 6.3))), su=rng.uniform(.7, 1.2)))
                        stat["lot_rubble"] += 1
            continue
        cells = split_block(block, [foot[k] for k in ks])
        hz = house_zone()
        for k, cell in zip(ks, cells):
            b = B[k]
            if hz is not None and any(hz[1][i].contains(foot[k].representative_point()) for i in hz[0].query(foot[k].representative_point())):
                stat["house_plot_skipped"] += 1                  # the house brings its own compound, gate and yard
                continue
            if cell.is_empty or cell.geom_type not in ("Polygon", "MultiPolygon"):
                continue
            cell = D.MK.A(cell.intersection(foot[k].buffer(14, join_style="mitre"), grid_size=.01))
            if cell.geom_type == "MultiPolygon":
                cell = max(cell.geoms, key=lambda q: q.area)
            if cell.geom_type != "Polygon" or cell.area < foot[k].area + 8:
                continue
            fam = FAM[b.walls[0].fam] if b.walls else "apartment"
            shop = any(w.shop for w in b.walls)
            r_ = D.rng_for("plot", c["name"], round(foot[k].centroid.x, 1), round(foot[k].centroid.y, 1))
            dress_plot(ov, items, stat, r_, cell, foot[k], fam, shop, street, allfoot, b.h)
    return ov, items, stat


def rand_in(poly, rng, tries=20):
    if poly.is_empty:
        return None
    x0, y0, x1, y1 = poly.bounds
    for _ in range(tries):
        q = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        if poly.contains(Point(q)):
            return np.array(q)
    return None


def dress_plot(ov, items, stat, rng, cell, fp, fam, shop, street, allfoot, h):
    house = fam == "bungalow"
    yard = D.MK.A(cell.difference(fp.buffer(.05), grid_size=.01))
    if yard.is_empty:
        return
    # which plot edges face the street
    front_zone = street.buffer(2.6)
    walled = house or (not shop and rng.random() < .35)
    paint = pick(rng, WALL_PAINT)
    gate_col = rng.randrange(GATE_COLS)
    gate_done = False
    other = allfoot.difference(fp.buffer(.3))
    runs = sorted(runs_of(cell), key=lambda ab: -np.hypot(*(ab[1] - ab[0])))
    fronts = [ab for ab in runs if front_zone.contains(Point(*((ab[0] + ab[1]) / 2)))]
    if walled:
        grille = rng.random() < (.4 if house else .6)
        su = rng.uniform(.9, 1.12)
        for a, b in runs:
            L = float(np.hypot(*(b - a)))
            t = (b - a) / L
            n = np.array([-t[1], t[0]])
            mid = (a + b) / 2
            if cell.contains(Point(*(mid + n * .3))):
                n = -n                                               # outward
            is_front = any(np.allclose(a, f[0]) and np.allclose(b, f[1]) for f in fronts)
            if not is_front and not house:
                continue                                             # apartments: road side only
            gaps = []
            if is_front and not gate_done and L >= 2.5:
                gw = 3.0 if L >= 5.5 else 1.0
                u = rng.uniform(.25, .75) * (L - gw - .8) + .4 + gw / 2
                gaps.append((u - gw / 2 - .2, u + gw / 2 + .2))
                g = a + t * u - n * .02
                items.append(D.item(f"DK_Gate{'Car' if gw > 2 else 'Ped'}{gate_col}", g[0], g[1], 0, n, sa=1.0))
                stat["gate"] += 1
                if gw > 2 and L - gw > 3.5:
                    u2 = u + gw / 2 + 1.0 if u + gw / 2 + 1.3 < L else u - gw / 2 - 1.0
                    gaps.append((u2 - .7, u2 + .7))
                    g2 = a + t * u2 - n * .02
                    items.append(D.item(f"DK_GatePed{gate_col}", g2[0], g2[1], 0, n))
                    stat["gate"] += 1
                gate_done = True
                # forecourt: paved strip from the gate to the house
                drive = LineString([g - n * .2, g - n * 9]).buffer(gw / 2 + .3, cap_style="flat").intersection(yard)
                ov.poly("paving", drive, D_Y(Y_PAVE), (214, 208, 198))
                stat["drive_m2"] += int(drive.area)
            # wall pieces between gaps; drop pieces that would stand in another building
            pieces, u0 = [], 0.0
            for g0, g1 in sorted(gaps):
                pieces.append((u0, max(u0, g0))); u0 = g1
            pieces.append((u0, L))
            for p0, p1 in pieces:
                s0 = p0
                while p1 - s0 > .3:
                    s1 = min(p1, s0 + rng.uniform(3.0, 4.0))
                    q = a + t * (s0 + s1) / 2 - n * .12
                    if other.distance(Point(*q)) > .4 and fp.distance(Point(*q)) > .25:
                        items.append(D.item("DK_WallGrille" if grille else "DK_Wall", q[0], q[1], 0, n, sa=s1 - s0, su=su, tint=hexcol(paint)))
                        stat["wall_m"] += s1 - s0
                        e = a + t * s1 - n * .12
                        if s1 < p1 - .3 or s1 == L:
                            items.append(D.item("DK_Pier", e[0], e[1], 0, n, su=su, tint=hexcol(paint)))
                    s0 = s1
        if house and cell.area > 600 and gate_done and rng.random() < .4:
            q = rand_in(yard.intersection(front_zone.buffer(4)).buffer(-1.4), rng)
            if q is not None:
                items.append(D.item("DK_Hut", q[0], q[1], 0, (1, 0), tint=hexcol(paint)))
                stat["hut"] += 1
    # ground: forecourt paving near the street, lawn or earth behind
    fore = yard.intersection(front_zone.buffer(5))
    if house:
        ov.poly("paving", fore, D_Y(Y_PAVE - .002), (226, 220, 208) if rng.random() < .6 else (200, 192, 180))
        rest = yard.difference(fore)
        if rng.random() < .35:
            ov.poly("grass", rest, D_Y(Y_LAWN), (150, 160, 104))
        else:
            ov.poly("dirt", rest, D_Y(Y_EARTH), (168, 150, 120))
    else:
        ov.poly("concrete", fore, D_Y(Y_PAVE - .002), (176, 170, 160))
        ov.poly("dirt", yard.difference(fore), D_Y(Y_EARTH), (150, 136, 112))
    stat["yard_m2"] += int(yard.area)
    stat["plots"] += 1
    # clutter in the back and side strips
    back = yard.difference(front_zone.buffer(3)).buffer(-.9)
    for _ in range(rng.choice((0, 0, 1, 1, 2, 3)) if not house else rng.choice((0, 0, 0, 1))):
        q = rand_in(back, rng)
        if q is not None:
            a = rng.uniform(0, 6.283)
            kind = rng.random()
            mesh = f"DK_Litter{rng.randint(0, 1)}" if kind < .45 else (f"DK_Rubble{rng.randint(0, 3)}" if kind < .85 else f"DK_Shed{rng.randint(0, 1)}")
            if mesh.startswith("DK_Shed") and back.buffer(-1.6).contains(Point(*q)) is False:
                continue
            items.append(D.item(mesh, q[0], q[1], 0, (math.cos(a), math.sin(a)), su=rng.uniform(.75, 1.15) if "Shed" not in mesh else 1))
            stat["clutter"] += 1


def D_Y(y):
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    t0 = time.time()
    W = D.World()
    names = [n for n in a.only.split(",") if n]
    todo = [c for c in W.chunks.values() if W.dressed(c) and (not names or c["name"] in names)]
    cache = DR.Cache(W)
    allitems, total, tris = [], Counter(), 0
    for i, c in enumerate(todo):
        ov, items, stat = chunk_plots(W, c, cache)
        if ov is not None:
            tris += ov.write(D.OUT / "overlay" / f"{c['name']}_plot.glb")
        allitems += items
        total.update(stat)
        if i % 25 == 0:
            print(f"[dress-plots] {i + 1}/{len(todo)} {c['name']} ({time.time() - t0:.0f}s)", flush=True)
    tag = "_part" if names else ""
    total = {k: int(v) for k, v in total.items()}
    (D.OUT / f"plots{tag}.json").write_text(json.dumps(dict(items=allitems, chunks=[c["name"] for c in todo], stats=total), separators=(",", ":")))
    print(f"[dress-plots] {len(todo)} chunks, overlay {tris:,} triangles, {len(allitems):,} instances, {time.time() - t0:.0f}s")
    print("[dress-plots]", total)


if __name__ == "__main__":
    main()
