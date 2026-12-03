"""Real 3D shop props (TRELLIS models made from the owner's images, assets/raw/sp-*.baked.glb) inside open shops.

kit.shop() asks plan() what stands in each open shop: units against the back wall, a counter near the opening and a
few floor items. Whatever a prop covers is not built procedurally any more (back-wall shelves, the plain counter box);
the rest of the shop (side shelves, tiles, tube light) stays. Placements collect in kit.SHOP_PROPS (mesh metres) and the
street generator turns them into layout 'instances' with instances(); Unreal places one shared mesh per prop
(tools/unreal/district_place.py, assets /Game/Jinnistan/Hero/props/sp_*).

TRELLIS models are about 1 m across, centred, front towards +z; SIZE gives each its real height in metres.
"""
import json
import math
import random
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "assets/raw"
SIZE = {"sp-grocery-shelf": 2.0, "sp-cloth-shelf": 2.1, "sp-accessory-wall": 1.9, "sp-cloth-bolts": 1.8, "sp-snack-strips": 1.75,
        "sp-drinks-fridge": 1.85, "sp-grocery-counter": 1.5, "sp-pharmacy-counter": .95, "sp-mobile-cabinet": 1.0,
        "sp-mithai-counter-a": 1.3, "sp-mithai-counter-b": 1.15, "sp-cash-counter": 1.0, "sp-tea-stall-a": 1.3,
        "sp-tea-stall-b": 1.3, "sp-tea-stall-c": 1.3, "sp-plastic-stools": .68, "sp-sacks": .75}
_box = {}


def box(name):
    """(lo, hi) of the model in its own metres, or None when the model isn't made (yet)"""
    if name not in _box:
        p = RAW / f"{name}.baked.glb"
        if not p.exists():
            _box[name] = None
        else:
            b = p.read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
            a = next(a for a in j["accessors"] if a.get("type") == "VEC3" and "min" in a)
            _box[name] = (a["min"], a["max"])
    return _box[name]


def dims(name, shrink=1.0):
    """real (width along the wall, height, depth), scale"""
    lo, hi = box(name)
    s = SIZE[name] / (hi[1] - lo[1]) * shrink
    return (hi[0] - lo[0]) * s, (hi[1] - lo[1]) * s, (hi[2] - lo[2]) * s, s


def have(name):
    return name in SIZE and box(name) is not None


# per shop category (kit.SELLS / goods.py): 0 grocery, 1 cloth, 2 pharmacy, 3 books, 4 electronics, 5 hardware, 6 food,
# 7 shoes, 8 clothes, 9 bottles.  back: wall units to choose from; counter; floor: (item, chance)
SETS = {0: dict(back=["sp-grocery-shelf", "sp-grocery-shelf", "sp-drinks-fridge", "sp-snack-strips"], counter=["sp-grocery-counter"],
                floor=[("sp-sacks", .7)]),
        1: dict(back=["sp-cloth-shelf", "sp-cloth-shelf", "sp-cloth-bolts"], counter=["sp-cash-counter"], floor=[]),
        2: dict(back=[], counter=["sp-pharmacy-counter"], floor=[]),
        3: dict(back=[], counter=["sp-cash-counter"], floor=[]),
        4: dict(back=["sp-accessory-wall"], counter=["sp-mobile-cabinet"], floor=[]),
        5: dict(back=[], counter=["sp-cash-counter"], floor=[]),
        7: dict(back=[], counter=["sp-cash-counter"], floor=[]),
        8: dict(back=["sp-cloth-shelf", "sp-cloth-bolts"], counter=["sp-cash-counter"], floor=[]),
        9: dict(back=[], counter=["sp-cash-counter"], floor=[])}


def plan(cat, u0, u1, D, clear, seed):
    """-> (props, covered back ranges, counter replaced?)   props: (name, u centre, w centre, scale), w < 0 inside the shop"""
    r = random.Random(seed * 7919 + 17)                  # own stream: the street's random draws stay as they were
    w = u1 - u0
    out, covered = [], []
    if cat == 6:                                         # eating place: tea stall + stools, or a mithai counter
        tea = r.random() < .55
        names = [r.choice([n for n in ("sp-tea-stall-a", "sp-tea-stall-b", "sp-tea-stall-c") if have(n)] or [None])] if tea else \
                [r.choice([n for n in ("sp-mithai-counter-a", "sp-mithai-counter-b") if have(n)] or [None])]
        if names[0] is None:
            return [], [], False
        W, H, Dp, s = dims(names[0])
        if W > w - .3 or Dp > D - 1.2:
            return [], [], False
        uc = u0 + .15 + W / 2 if r.random() < .5 else u1 - .15 - W / 2
        out.append((names[0], uc, -.3 - Dp / 2, s))
        if tea and have("sp-plastic-stools"):
            Ws, _, Ds, ss = dims("sp-plastic-stools")
            free = (uc + W / 2 + .2, u1 - .15) if uc < (u0 + u1) / 2 else (u0 + .15, uc - W / 2 - .2)
            if free[1] - free[0] > Ws:
                out.append(("sp-plastic-stools", (free[0] + free[1]) / 2, -.35 - Ds / 2 - r.uniform(0, .4), ss))
        return out, [], True
    S = SETS.get(cat)
    if not S:
        return [], [], False
    m = .45                                              # side walls carry procedural shelves (goods.stock): stay clear of them
    depth_back = 0.0
    pool = [n for n in S["back"] if have(n)]
    u = u0 + m
    while pool:                                          # back wall, left to right
        n = r.choice(pool)
        W, H, Dp, s = dims(n)
        if H > clear - .1:
            W, H, Dp, s = dims(n, (clear - .1) / H)
            if H < SIZE[n] * .85:
                pool.remove(n); continue
        if u + W > u1 - m:
            pool = [p for p in pool if dims(p)[0] <= u1 - m - u]
            continue
        out.append((n, u + W / 2, -D + .03 + Dp / 2, s))
        covered.append((u, u + W)); depth_back = max(depth_back, Dp)
        u += W + r.uniform(.02, .12)
    counter = False
    cn = [n for n in S["counter"] if have(n)]
    if cn:
        n = r.choice(cn)
        W, H, Dp, s = dims(n)
        lim = min(w * .62, w - 2 * m)
        if W > lim:
            W, H, Dp, s = dims(n, lim / W)
        if W >= dims(n)[0] * .8 and -.35 - Dp > -D + .03 + depth_back + .6:     # leaves an aisle behind the counter
            a = r.uniform(u0 + m, u1 - m - W)
            out.append((n, a + W / 2, -.35 - Dp / 2, s)); counter = True
            for fn, p in S["floor"]:
                if have(fn) and r.random() < p:
                    Wf, Hf, Df, sf = dims(fn)
                    gaps = [(u0 + m, a - .15), (a + W + .15, u1 - m)]
                    g = max(gaps, key=lambda g: g[1] - g[0])
                    if g[1] - g[0] > Wf and -.3 - Df > -D + depth_back + .4:
                        out.append((fn, (g[0] + g[1]) / 2, -.3 - Df / 2, sf))
    return out, covered, counter


def record(f, name, u, w, floor, s):
    """kit.Frame f, shop floor height -> one placement in mesh metres (x east, y up, z south)"""
    p = f.P(u, floor, w)
    return dict(name=name, x=float(p[0]), z=float(p[2]), floor=float(floor), face=(float(f.n[0]), float(f.n[2])), scale=float(s))


def instances(recs, origin, avoid=None):
    """placements -> layout 'instances' (world metres east / south); avoid: shapely area in mesh metres to keep clear"""
    from shapely.geometry import Point
    out = []
    for q in recs:
        if avoid is not None and avoid.distance(Point(q["x"], q["z"])) < 1.0:
            continue
        lo, hi = box(q["name"])
        yaw = math.degrees(math.atan2(q["face"][1], q["face"][0])) - 90      # model front (+z) looks along face
        out.append(dict(glb=str(RAW / f"{q['name']}.baked.glb"), e=q["x"] + origin[0], s=q["z"] + origin[1],
                        y=q["floor"] - lo[1] * q["scale"] + .005, yaw=yaw, scale=q["scale"], kind="shop"))
    return out
