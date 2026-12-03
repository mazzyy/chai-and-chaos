"""Turn house land into real houses (docs/houses-plan.md). Offline only: writes plans, changes no map file.
  1. --lib     house library: every type x size x 3 seeds -> build/city/houses/lib/HS_<type>_<size>_<seed>.glb + lib.json
  2. (default) placement: every house candidate of build/city/houses/survey.json gets its real plot (the block between
               the roads split between its buildings), the street side and a house from the library that fits the plot
               (stretched at most 20 %); neighbours never get the same type. -> build/city/houses/place.json:
       items   [[mesh, east, south, y, th, sx, sz, 1, 0], ...]   mesh x = along the street, z = into the plot
       attach  props of each house (owner's doors / gate model, palms, neem, parked cars) as world instances
       remove  [chunk, building key, footprint] old map buildings that the houses replace
  tools/.venv/bin/python tools/city/house_place.py --lib
  tools/.venv/bin/python tools/city/house_place.py [--only SM_Chunk_a,...]"""
import argparse
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import nearest_points, unary_union
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
import dress_plots as DP  # noqa: E402
import dress_roads as DR  # noqa: E402
import house_kit as HK  # noqa: E402
import walls as WL  # noqa: E402
OUT = D.ROOT / "build" / "city" / "houses"
LIB = OUT / "lib"
SEEDS = 3
# which types a plot gets: (area, plot class) -> weights. DHA = Sea View district (DHA Phase 5 / 6 / 7), PECHS = Mazar
MIX = {
    "dha": {2000: {"luxe": 4, "medit": 3, "cubist": 3, "V1": 2, "V2": 2},
            1000: {"luxe": 2, "medit": 3, "cubist": 3, "V1": 2, "V2": 2, "dha80": 2, "warm": 2},
            500: {"dha80": 4, "warm": 3, "cubist": 2, "medit": 2, "V1": 2, "V2": 2, "seventies": 2},
            240: {"bahria": 3, "newbuild": 3, "warm": 2, "dha80": 1},
            120: {"bahria": 2, "newbuild": 2, "row": 2}},
    "pechs": {2000: {"seventies": 3, "pechs50": 3, "dha80": 2},
              1000: {"seventies": 3, "pechs50": 4, "dha80": 2, "warm": 1},
              500: {"pechs50": 4, "seventies": 4, "dha80": 2, "newbuild": 1, "warm": 1},
              240: {"pechs50": 2, "seventies": 2, "newbuild": 3, "bahria": 2},
              120: {"newbuild": 3, "bahria": 2, "row": 1}},
}
STRETCH = (0.8, 1.22)


def lib_name(kind, si, seed):
    return f"HS_{kind}_{si}_{seed}"


def build_lib():
    LIB.mkdir(parents=True, exist_ok=True)
    for f in LIB.glob("HS_*.glb"):
        f.unlink()
    lib, t0 = {}, time.time()
    for kind, (_, sizes) in HK.TYPES.items():
        for si, (W, Dd) in enumerate(sizes):
            for sd in range(SEEDS):
                name = lib_name(kind, si, sd)
                m, info = HK.build(kind, W, Dd, 1000 + hash((kind, si, sd)) % 100000 if False else 1000 + si * 37 + sd * 101 + len(kind) * 7)
                w = D.E.GLBWriter()
                w.mesh(name, m.prims())
                w.write(LIB / f"{name}.glb")
                lib[name] = dict(kind=kind, W=W, D=Dd, tris=m.ntris(), foot=info["foot"], top=info["top"], attach=info["attach"])
    (LIB / "lib.json").write_text(json.dumps(lib, indent=0))
    tris = [v["tris"] for v in lib.values()]
    print(f"[house-lib] {len(lib)} houses, triangles min {min(tris):,} median {int(np.median(tris)):,} max {max(tris):,}, total {sum(tris):,} ({time.time() - t0:.0f}s)")


def area_of(region):
    return "pechs" if region == "karachi-mazar" else "dha"


def street_frame(fp, street, rect_axes):
    """N (into the plot, world east/south) from the nearest street, snapped to the footprint's own axes; T so that
    rot90(T) = N (the library meshes have x along the street, z into the plot)"""
    c = fp.centroid
    q = nearest_points(street.boundary if street.geom_type != "LineString" else street, c)[0]
    v = np.array([c.x - q.x, c.y - q.y])
    nv = np.linalg.norm(v)
    if nv < 1e-6:
        return None
    v /= nv
    best = max(rect_axes + [-a for a in rect_axes], key=lambda a: a @ v)
    if best @ v < .6:
        best = v
    N = best / np.linalg.norm(best)
    T = np.array([N[1], -N[0]])
    return T, N, float(nv)


def rect_axes(poly):
    r = poly.minimum_rotated_rectangle
    q = np.asarray(r.exterior.coords)
    a = q[1] - q[0]
    a = a / max(np.linalg.norm(a), 1e-9)
    return [a, np.array([-a[1], a[0]])]


def plot_box(cell, fp, T, N):
    """plot rectangle in the street frame: the footprint plus usual Karachi setbacks (front 5-7.5 m, sides 1.2-2 m,
    back 1.5-3 m), never beyond the cell (the share of the block, so neighbours never overlap). Returns
    (origin = front-left corner, W along T, D along N, footprint box (u0, u1, v0, v1) relative to the origin)"""
    F = np.asarray(fp.exterior.coords if fp.geom_type == "Polygon" else max(fp.geoms, key=lambda g: g.area).exterior.coords)
    o = F.mean(0)
    fu, fv = (F - o) @ T, (F - o) @ N
    def extent(g, axis):
        if g.is_empty:
            return None
        P = np.concatenate([np.asarray(q.exterior.coords) for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon"])
        x = (P - o) @ axis
        return x.min(), x.max()
    big = 200.0
    side = cell.intersection(Polygon([o + T * -big + N * fv.min(), o + T * big + N * fv.min(), o + T * big + N * fv.max(), o + T * -big + N * fv.max()]))
    deep = cell.intersection(Polygon([o + T * fu.min() + N * -big, o + T * fu.max() + N * -big, o + T * fu.max() + N * big, o + T * fu.min() + N * big]))
    se, de = extent(side, T), extent(deep, N)
    if se is None or de is None:
        return None
    u0, u1 = max(se[0], fu.min() - 2.0), min(se[1], fu.max() + 2.0)
    v0, v1 = max(de[0], fv.min() - 7.5), min(de[1], fv.max() + 3.0)
    if u1 - u0 < (fu.max() - fu.min()) * .9 or v1 - v0 < (fv.max() - fv.min()) + .5:
        return None                                              # attached houses (PECHS rows) have no side gap: allowed
    O = o + T * u0 + N * v0
    return O, float(u1 - u0), float(v1 - v0), (float(fu.min() - u0), float(fu.max() - u0), float(fv.min() - v0), float(fv.max() - v0))


def choose(lib_sizes, kind_w, W, Dd, rng, avoid):
    """(kind, size index, sx, sz, slack) whose plot fits W x D: stretch within STRETCH, or a smaller house centred in
    a wider / deeper plot (the slack is open ground beside or behind it, at most 30 % wider, 40 % deeper)"""
    opts = []
    for kind, w in kind_w.items():
        if kind in avoid:
            continue
        for si, (lw, ld) in enumerate(HK.TYPES[kind][1]):
            rx, rz = W / lw, Dd / ld
            if not (STRETCH[0] <= rx <= 1.3 and STRETCH[0] <= rz <= 1.4):
                continue
            sx, sz = min(rx, STRETCH[1]), min(rz, 1.12)
            fit = abs(math.log(rx)) + .5 * abs(math.log(rz))
            opts.append((w * math.exp(-5 * fit) * rng.uniform(.7, 1.3), kind, si, sx, sz, (W - lw * sx) / 2))
    if not opts:
        return None
    return max(opts)[1:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.lib:
        build_lib()
        return
    lib = json.loads((LIB / "lib.json").read_text())
    survey = json.loads((OUT / "survey.json").read_text())
    cand = defaultdict(dict)
    for r in survey:
        if r["cls"] != "not_house":
            cand[r["chunk"]][(r["key"][0], r["key"][1], r["key"][2])] = r
    W_ = D.World()
    cache = DR.Cache(W_)
    names = [n for n in a.only.split(",") if n] or sorted(cand)
    items, attach, remove, stat, t0 = [], [], [], Counter(), time.time()
    placed_pts = []
    for ci, name in enumerate(names):
        c = W_.chunks[name]
        if not W_.dressed(c) or name not in cand:
            continue
        # street = tarmac + pavement of this chunk and its neighbours (plots at chunk edges see the road next door)
        geo = [cache(W_.chunks[n]) for n in W_.chunks if abs(W_.chunks[n]["x"] - c["x"]) <= 1 and abs(W_.chunks[n]["z"] - c["z"]) <= 1]
        V = D.MK.A
        street = V(shapely.union_all([V(g[0]) for g in geo] + [V(g[2]) for g in geo], grid_size=.01))
        cb = box(c["east"] - 30, c["south"] - 30, c["east"] + 430, c["south"] + 430)
        street = street.intersection(cb.buffer(20))
        B = {k: b for k, b in WL.load(W_.w, {name}).items() if b.poly is not None and b.poly.area > 8}
        foot = {k: V(b.poly.buffer(0)) for k, b in B.items()}
        ground = V(cb.difference(V(street.buffer(.15)), grid_size=.01))
        keys = list(foot)
        ftree = shapely.STRtree([foot[k] for k in keys])
        done_cells = {}
        for blk in getattr(ground, "geoms", [ground]):
            if blk.geom_type != "Polygon" or blk.area < 30:
                continue
            ks = [keys[i] for i in ftree.query(blk) if foot[keys[i]].intersection(blk).area > .5 * foot[keys[i]].area]
            if not any((k[0], round(k[1], 6), k[2]) in cand[name] for k in ks):
                continue
            cells = DP.split_block(blk, [foot[k] for k in ks])
            for k, cell in zip(ks, cells):
                done_cells[k] = cell
        rng = D.rng_for("houses", name)
        prev_kinds = []
        for k, b in B.items():
            kk = (k[0], round(k[1], 6), k[2])
            if kk not in cand[name]:
                continue
            r = cand[name][kk]
            cell = done_cells.get(k)
            fp = foot[k]
            if cell is None or cell.is_empty:
                stat["no_cell"] += 1
                continue
            cell = D.MK.A(shapely.union_all([cell, fp], grid_size=.01))     # the pavement band can overlap the house itself
            if cell.geom_type == "MultiPolygon":
                cell = max(cell.geoms, key=lambda g: g.area)
            fr = street_frame(fp, street, rect_axes(fp))
            if fr is None or fr[2] > 45:
                stat["no_street"] += 1
                continue
            T, N, dist = fr
            pb = plot_box(cell, fp, T, N)
            if pb is None:
                stat["no_box"] += 1
                continue
            O, Wp, Dp, fbox = pb
            mix = MIX[area_of(r["region"])][r["plot"] or 500]
            near = [kind for p, kind in placed_pts[-60:] if np.hypot(*(p - fp.centroid.coords[0])) < 30]
            ch = choose(lib, mix, Wp, Dp, rng, set(near[-2:]))
            if ch is None:                                     # try every type before giving up
                ch = choose(lib, {t: 1 for t in HK.TYPES}, Wp, Dp, rng, set())
            if ch is None:
                stat["no_fit"] += 1
                continue
            kind, si, sx, sz, slack = ch
            O = O + T * slack
            seed = rng.randrange(SEEDS)
            mesh = lib_name(kind, si, seed)
            th = math.atan2(-T[1], T[0])
            items.append([mesh, round(float(O[0]), 3), round(float(O[1]), 3), 0.0, round(th, 5), round(sx, 4), round(sz, 4), 1.0, 0])
            for at in lib[mesh]["attach"]:
                q = O + T * at["u"] * sx + N * at["v"] * sz
                attach.append(dict(at, e=round(float(q[0]), 3), s=round(float(q[1]), 3), T=[round(float(x), 5) for x in T], N=[round(float(x), 5) for x in N]))
            remove.append([name, [k[0], k[1], k[2], list(k[3])], [[round(x, 2), round(y, 2)] for x, y in np.asarray(fp.exterior.coords if fp.geom_type == "Polygon" else max(fp.geoms, key=lambda g: g.area).exterior.coords)]])
            placed_pts.append((np.array(fp.centroid.coords[0]), kind))
            stat[kind] += 1
            stat["placed"] += 1
        if ci % 10 == 0:
            print(f"[house-place] {ci + 1}/{len(names)} {name}: {stat['placed']} houses ({time.time() - t0:.0f}s)", flush=True)
    tag = "_part" if a.only else ""
    (OUT / f"place{tag}.json").write_text(json.dumps(dict(items=items, attach=attach, remove=remove, stats=dict(stat)), separators=(",", ":")))
    print(f"[house-place] {stat['placed']:,} houses placed ({time.time() - t0:.0f}s):", dict(stat))


if __name__ == "__main__":
    main()
