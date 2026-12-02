"""Plan the 3D facade units (tools/city/modules.py) on every exposed wall of the generic OSM buildings.
Skips Clifton, every chunk a hero street has cut (build/hero/*/strip), towers (glass curtain walls keep their look)
and walls hidden by a neighbour. Output: build/city/plan.json
  {"units": [names], "chunks": {chunk: [[unit, east, south, up, theta, scale_along, scale_up, tint], ...]},
   "buildings": {chunk: [[[e, s], ...] footprint, ...]}}       theta: out-of-wall direction, radians CCW from east to north
  tools/.venv/bin/python tools/city/plan.py [--area e0,s0,e1,s1]"""
import argparse
import json
import math
import random
import sys
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from shapely.geometry import box as sbox

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
import modules as M  # noqa: E402
import walls as WL  # noqa: E402

OUT = ROOT / "build" / "city"
SKIP_REGIONS = {"karachi-clifton"}
H, W = M.H, M.W


# Karachi wall paint (sRGB): weathered cream and beige most of all, then the pastels of Saddar walk-ups and the odd strong colour
PAINT = {
    "apartment": [((226, 214, 190), 6), ((214, 196, 166), 5), ((236, 228, 212), 4), ((206, 186, 160), 3), ((222, 192, 176), 2),
                  ((190, 204, 196), 2), ((206, 214, 222), 1), ((232, 216, 160), 2), ((196, 168, 140), 2), ((240, 238, 232), 3),
                  ((188, 150, 132), 1), ((166, 186, 170), 1)],
    "block": [((210, 208, 202), 5), ((196, 194, 188), 4), ((222, 216, 204), 3), ((186, 180, 170), 2), ((228, 226, 222), 2)],
    "bungalow": [((244, 242, 236), 6), ((236, 228, 212), 4), ((232, 220, 196), 3), ((222, 226, 218), 2), ((240, 222, 206), 2)],
    "stone": [((255, 255, 255), 1)],                               # stone keeps its own colour
}


def paint(fam, seed):
    opts = PAINT.get(fam, PAINT["apartment"])
    r = (seed * 7919.31) % 1 * sum(w for _, w in opts)
    for c, w in opts:
        r -= w
        if r < 0:
            return c[0] * 65536 + c[1] * 256 + c[2]
    return 0xFFFFFF


def hero_chunks():
    out = set()
    for f in (ROOT / "build" / "hero").glob("*/strip/strip.json"):
        out |= {d["name"] for d in json.loads(f.read_text()) if d["kind"] == "chunks"}
    return out


def pack(tint):
    r, g, b = (int(round(min(max(c, 0), 1) * 255)) for c in tint)
    return r * 65536 + g * 256 + b


def h01(*k):
    return random.Random(zlib.crc32(repr(k).encode())).random()


def plan(area=None):
    t0 = time.time()
    world = json.loads((WL.U / "world.json").read_text())
    skip = hero_chunks()
    chunks = [c for c in world["chunks"] if "file" in c and not (set(c.get("regions") or []) & SKIP_REGIONS)
              and Path(c["file"]).stem not in skip
              and (area is None or sbox(*area).intersects(sbox(c["east"], c["south"], c["east"] + 400, c["south"] + 400)))]
    names = {Path(c["file"]).stem for c in chunks}
    B = WL.load(world, names)
    WL.classify(B, WL.road_geoms(world, names))
    WL.mark_signs(B, WL.sign_points(world, area))
    units = json.loads((M.OUT / "modules.json").read_text())["units"]
    import respect
    worship = respect.footprints(world)
    wtree = __import__("shapely").STRtree([P for _, P in worship])
    def holy(poly):
        for i in wtree.query(poly):
            P = worship[i][1]
            ov = poly.intersection(P).area
            if ov > .3 * min(poly.area, P.area):
                return True
        return False
    # walls lying on top of a wall of another (overlapping) building: the taller building keeps the facade there
    import shapely
    from shapely.geometry import LineString
    allw = [w for b in B.values() for w in b.walls]
    bh = {b.key: b.h for b in B.values()}
    segs = [LineString([tuple(w.a), tuple(w.b)]) for w in allw]
    stree = shapely.STRtree(segs)
    covered = {}
    for i, w in enumerate(allw):
        ivs = []
        t = (w.b - w.a) / max(w.L, 1e-6)
        for j in stree.query(segs[i], predicate="dwithin", distance=0.05):
            o = allw[j]
            if o.bkey == w.bkey or o.n @ w.n < .999:
                continue
            cr = lambda v: t[0] * v[1] - t[1] * v[0]
            if abs(cr(o.a - w.a)) > .05 or abs(cr(o.b - w.a)) > .05:
                continue                                     # not on the same line
            if not (bh[o.bkey] > bh[w.bkey] or (bh[o.bkey] == bh[w.bkey] and o.bkey < w.bkey)):
                continue                                     # this wall is the one that stays
            t0, t1 = sorted((float((o.a - w.a) @ t), float((o.b - w.a) @ t)))
            t0, t1 = max(t0, 0.0), min(t1, w.L)               # only the part that really lies on this wall
            if t1 - t0 > .05:
                ivs.append((t0, t1, bh[o.bkey]))
        if ivs:
            covered[id(w)] = ivs
    have = set(units)
    out, foot, cuts, stats = defaultdict(list), defaultdict(list), defaultdict(list), Counter()
    for b in B.values():
        fam = M.WL_FAM[b.walls[0].fam] if hasattr(M, "WL_FAM") else WL.FAMILIES[b.walls[0].fam]
        if fam == "tower" or fam not in M.FAMILY_STYLES:
            stats["skipped tower"] += 1
            continue
        if area is not None and not sbox(*area).intersects(b.poly):
            continue
        if holy(b.poly):
            stats["places of worship left as they are"] += 1
            continue
        seed = b.walls[0].seed
        si = M.FAMILY_STYLES[fam][int(seed * 997) % len(M.FAMILY_STYLES[fam])]
        st = M.STYLES[si]
        sname = st["name"].replace("-", "_")
        U = lambda kind, v: f"CM_{sname}_{kind}{v % M.KINDS[kind]}"
        tint = paint(fam, seed)
        ch = b.walls[0].chunk
        foot[ch].append([[round(x, 2), round(y, 2)] for x, y in b.poly.exterior.coords] if b.poly.geom_type == "Polygon"
                        else [[round(x, 2), round(y, 2)] for x, y in max(b.poly.geoms, key=lambda g: g.area).exterior.coords])
        stats["buildings"] += 1
        # the old builder rounded storeys: keep its height, stretch the units a little so whole storeys fit
        nf = max(1, round(b.h / H))
        sy = b.h / (nf * H)
        bal_cols = {}
        ends = {}
        for w in b.walls:
            t = np.array([-w.n[1], w.n[0]])
            if np.dot(w.b - w.a, t) < 0:
                w.a, w.b = w.b, w.a
            ends[tuple(np.round(w.a, 1))] = w
        for wi, w in enumerate(b.walls):
            L = w.L
            if L < 1.2 or w.y1 - w.y0 < 2.0:
                continue
            t = (w.b - w.a) / L
            theta = math.atan2(-w.n[1], w.n[0])           # (east, south) normal -> CCW from east toward north
            n = w.bays
            bw = L / n
            if bw < 1.9 or bw > 4.6:                        # odd wall: whole storeys of plain skin stretched to fit
                n = max(1, round(L / 3.0))
                bw = L / n
            sz = bw / W
            plain = bw < 1.9 or bw > 4.6
            shopwall = getattr(w, "signs", 0) > 0 or (w.shop and w.road < 4)   # old signboards mark the shop fronts
            street = w.road < 14
            for i in range(n):
                pos = w.a + t * (bw * (i + .5))
                cov = [h_ for t0, t1, h_ in covered.get(id(w), ()) if t0 - .01 <= bw * (i + .5) <= t1 + .01]
                if cov and max(cov) >= b.h - .05:            # the taller coincident wall carries this bay
                    stats["covered bays"] += 1
                    continue
                col_bal = h01(seed, wi, i, "b") < st["bal_p"] * (1.4 if street else .6) and not plain
                for f in range(nf):
                    y = f * H * sy
                    if (f + 1) * H * sy <= w.blocked_to + .3:   # behind the neighbour
                        stats["hidden storeys"] += 1
                        continue
                    r = h01(seed, wi, i, f)
                    v = int(r * 1000)
                    if plain:
                        kind = "win" if f else "gwin"
                    elif f == 0:
                        if w.door >= 0 and w.u0 <= w.door < w.u0 + w.bays and i == w.door - w.u0 and not shopwall:
                            kind = "door"
                        else:
                            kind = "shop" if shopwall and fam != "bungalow" else "gwin"
                    elif f == 1 and shopwall and fam != "bungalow":
                        kind = "low"
                    elif col_bal:
                        kind = "bal"
                    else:
                        kind = "winac" if r < st["ac_p"] else "win"
                    name = U(kind, v)
                    if name not in have:
                        name = U("gwin" if f == 0 else "win", v)
                    out[ch].append([name, round(pos[0], 3), round(pos[1], 3), round(y, 3), round(theta, 4), round(sz, 4), round(sy, 4), tint])
                    stats[kind] += 1
                # the parapet cap along the whole wall top, one per bay
                if w.blocked_to < b.h - .3:
                    out[ch].append([U("cap", 0), round(pos[0], 3), round(pos[1], 3), round(b.h, 3), round(theta, 4), round(sz, 4), 1.0, tint])
                    stats["cap"] += 1
            if shopwall and not plain and w.blocked_to < .3 and fam != "bungalow" and id(w) not in covered:
                # shops look into the building and the sign band is recessed: the old wall goes from 0 to the band's top
                # (one-storey shops: to the top of the shop opening, the lintel covers the rest)
                cy = (H + 0.95) * sy if nf >= 2 else 2.95 * sy
                cuts[ch].append([round(w.a[0], 3), round(w.a[1], 3), round(w.b[0], 3), round(w.b[1], 3), round(cy, 3)])
                stats["cut walls"] += 1
            # outside corner at the wall's end b: square column filling the notch between the two skins
            nxt = ends.get(tuple(np.round(w.b, 1)))
            if nxt is not None and nxt is not w and np.dot(nxt.n, t) > .5 and id(w) not in covered and id(nxt) not in covered:
                lo = max(w.blocked_to, nxt.blocked_to)
                for f in range(nf):
                    if (f + 1) * H * sy <= lo + .3:
                        continue
                    out[ch].append([U("corner", 0), round(w.b[0], 3), round(w.b[1], 3), round(f * H * sy, 3), round(theta, 4), 1.0, round(sy, 4), tint])
                    stats["corner"] += 1
    total = sum(len(v) for v in out.values())
    OUT.mkdir(parents=True, exist_ok=True)
    name = "plan.json" if area is None else "plan_area.json"
    (OUT / name).write_text(json.dumps(dict(units=sorted(units), chunks=out, buildings=foot, cuts=cuts), separators=(",", ":")))
    print(f"{len(chunks)} chunks, {total:,} units -> {OUT / name}")
    print(", ".join(f"{k} {v:,}" for k, v in stats.most_common()))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--area", help="e0,s0,e1,s1 in world.json metres")
    a = ap.parse_args()
    plan([float(x) for x in a.area.split(",")] if a.area else None)
