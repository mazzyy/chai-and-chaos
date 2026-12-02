"""Hero street 2: 27th Street, DHA (Clifton side). 250 m of a 500 sq yd villa lane, walking north-west towards Bahria Icon.
Plots are cut square to the street at 13.7 m (45 ft); OSM footprints (where they exist) set each house's size, other plots
get a house of the usual size. Houses are our own V1-V3 designs (tools/hero/villa_kit.py), not copies of real ones.
Output: build/hero/dha_27th/*.glb + layout.json (positions in world.json metres: east, south).
Data (c) OpenStreetMap contributors (ODbL)."""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring, unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
import villa_kit as VK  # noqa: E402
from kit import lin, tube  # noqa: E402

NAME, PREFIX = "dha_27th", "DH_"
OUT = ROOT / "build" / "hero" / NAME
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.glb"):
    old.unlink()
WAY = 58724267                     # 27th Street
S0, S1 = 28, 278                   # metres from the south-east end (Khayaban-e-Shamsheer)
HALF, WL = 3.2, 6.0                # carriageway half width (OSM width 6.4), boundary-wall line from the centre
PW, PD = 13.72, 30.48              # plot: 45 x 100 ft
SEED = 27

world = json.loads((ROOT / "build/unreal/world.json").read_text())
delta = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"]["clifton"]
ox, oz = world["origin"]["east"], world["origin"]["south"]
grid = C.Grid(C.load_config())
osm = json.loads((ROOT / "data/osm/karachi-clifton.json").read_text())
G = lambda p: (lambda e, n: (e - ox + delta[0], -n - oz + delta[1]))(*grid.en(p["lon"], p["lat"]))

road, others, polys = None, [], []
for el in osm["elements"]:
    t = el.get("tags", {})
    if el["type"] != "way" or "geometry" not in el:
        continue
    pts = [G(p) for p in el["geometry"]]
    if "highway" in t:
        if el["id"] == WAY:
            road = LineString(pts[::-1])                         # south-east -> north-west
        elif t["highway"] not in ("footway", "steps", "path", "pedestrian") and len(pts) > 1:
            others.append(LineString(pts))
    elif "building" in t and len(pts) > 3:
        p = Polygon(pts).buffer(0)
        if p.area > 20:
            polys.append(p)
seg = substring(road, S0, S1)
c0 = seg.interpolate(.5, normalized=True)
O = np.array([round(c0.x), round(c0.y)], float)
from shapely.affinity import translate  # noqa: E402
sh = lambda g: translate(g, -O[0], -O[1])
road, seg = sh(road), sh(seg)
others = [sh(o) for o in others]
others = [o for o in others if o.distance(road) < 60]
polys = [sh(p) for p in polys]
cross = unary_union([o.buffer(HALF + 2.5) for o in others if o.distance(seg) < 2 and not o.buffer(.5).contains(seg.interpolate(.5, normalized=True))])
print(f"segment {seg.length:.0f} m, origin {O}, {len(polys)} OSM buildings around, cross streets: {len(others)}")


def frame_at(s):
    s = min(max(s, 0), seg.length)
    a, b = seg.interpolate(max(s - 1, 0)), seg.interpolate(min(s + 1, seg.length))
    t = np.array([b.x - a.x, b.y - a.y])
    t /= np.linalg.norm(t)
    p = seg.interpolate(s)
    return np.array([p.x, p.y]), t, np.array([-t[1], t[0]])


rng = random.Random(SEED)
meshes = {}
ground, poles, clutter, trees, proxies = K.Mesh(), K.Mesh(), K.Mesh(), K.Mesh(), {}
plots, footprints_used, houses, gates, gens = [], [], [], [], []

# ------------------------------------------------------------------ plots, square to the street
kinds_seq = []
for side in (1, -1):
    s = 3.0 if side == 1 else 9.5
    while s + PW < seg.length - 2:
        mid, t, perp = frame_at(s + PW / 2)
        n = perp * side
        o = mid - t * PW / 2 + n * WL
        pf = VK.PF(o, t, n, rng.random())
        rect = Polygon([pf.xz(0, 0), pf.xz(PW, 0), pf.xz(PW, PD), pf.xz(0, PD)])
        if not cross.is_empty and rect.buffer(-.5).intersects(cross):
            s += 4
            continue
        plots.append(dict(side=side, s=s, pf=pf, rect=rect))
        s += PW
print(len(plots), "plots")
n_pl = len(plots)
special = rng.sample(range(2, n_pl - 2), 3)
kind = {special[0]: "empty", special[1]: "site", special[2]: "empty"} if n_pl > 30 else {special[0]: "empty", special[1]: "site"}

wsum = {"V1": .4, "V2": .3, "V3": .3}
last = {1: None, -1: None}
for i, P in enumerate(plots):
    pf, rect, side = P["pf"], P["rect"], P["side"]
    m = K.Mesh()
    r = random.Random(SEED * 1000 + i)
    k = kind.get(i, "house")
    # ground of the plot (yard level)
    pf.flat(m, "slabs", .1, PW - .1, -.03, PD - VK.WALL_T, VK.P0, lin(214, 206, 192), .7)
    left_wall = True
    right_wall = i + 1 >= n_pl or plots[i + 1]["side"] != side or abs(plots[i + 1]["s"] - P["s"] - PW) > .5
    if k == "empty":
        VK.empty_plot(m, pf, r, PW, PD)
        pf.flat(m, "dust", .05, PW - .05, 0, PD - VK.WALL_T, VK.P0 + .005, lin(204, 182, 146), .6)
        P["kind"] = k
        meshes[f"{PREFIX}Plot_{i:02d}"] = m
        continue
    if k == "site":
        VK.building_site(m, pf, r, PW, PD)
        pf.flat(m, "dust", .05, PW - .05, 0, PD - VK.WALL_T, VK.P0 + .005, lin(196, 176, 140), .6)
        pf.box(m, "plasterold", 0, PW, PD - VK.WALL_T, PD, 0, VK.WALL_H + .1, lin(206, 200, 188), .5, sides="front back")
        P["kind"] = k
        meshes[f"{PREFIX}Plot_{i:02d}"] = m
        continue
    # style: never the same family as the neighbour
    fams = [f for f in wsum if f != last[side]]
    fam = r.choices(fams, [wsum[f] for f in fams])[0]
    last[side] = fam
    st = r.choice(VK.STYLES[fam])
    # house size: from the OSM footprint on this plot if there is one
    inside = [p for p in polys if rect.contains(p.centroid)]
    if inside:
        p = max(inside, key=lambda q: q.area)
        footprints_used.append(p)
        uv = [((np.array(c) - pf.o) @ pf.t, (np.array(c) - pf.o) @ pf.n) for c in p.exterior.coords]
        us, vs = [a for a, b in uv], [b for a, b in uv]
        hu0, hu1 = max(min(us), .9), min(max(us), PW - .9)
        hv0, hv1 = max(min(vs), 5.6), min(max(vs), PD - 2.2)
        if hu1 - hu0 < 7 or hv1 - hv0 < 10:
            inside = []
    if not inside:
        hu0, hu1 = r.uniform(.9, 1.4), PW - r.uniform(.9, 1.4)
        hv0 = r.uniform(5.8, 7.4)
        hv1 = min(hv0 + r.uniform(16.5, 19.5), PD - 2.2)
    porch = "left" if r.random() < .5 else "right"
    gate_u = .7 if porch == "left" else PW - .7 - 5.0
    runs, (g0, g1), (pu0, pu1) = VK.boundary(m, pf, st, r, PW, PD, gate_u, left=left_wall, right=right_wall)
    top = VK.house(m, pf, st, r, hu0, hu1, hv0, hv1, porch)
    houses.append((pf, hu0, hu1, hv0, hv1, top))
    # front yard: drive, lawn, guard room, hedge / bougainvillea along the wall
    d0, d1 = min(g0, hu0 + (0 if porch == "left" else hu1 - hu0 - 5.6)), max(g1, hu0 + (5.6 if porch == "left" else hu1 - hu0))
    pf.flat(m, "slabs", d0, d1, VK.WALL_T, hv0 - .1, VK.P0 + .01, lin(*r.choice(((200, 192, 178), (172, 160, 146), (150, 146, 140)))), .75)
    lawn = (d1 + .3, PW - .3) if porch == "left" else (.3, d0 - .3)
    guard = r.random() < .65
    gr0 = pu1 + .25 if pu0 > g0 else pu0 - 2.25
    if lawn[1] - lawn[0] > 1:
        pf.flat(m, "lawn", lawn[0], lawn[1], VK.WALL_T + 1.1, hv0 - .3, VK.P0 + .02, lin(*r.choice(((92, 116, 56), (110, 120, 64), (124, 118, 70)))), .8)
    if guard:
        VK.guard_room(m, pf, gr0, r, st["bwcol"] if st["bwall"] != "stone" else lin(230, 226, 216))
    for u0, u1 in runs:
        cut = [(gr0 - .1, gr0 + 2.1)] if guard else []
        x = u0
        for c0_, c1_ in cut + [(u1, u1)]:
            if c0_ > x + .8 and c0_ <= u1 + .01:
                VK.hedge(m, pf, x + .1, min(c0_, u1) - .1, VK.WALL_T + .05, VK.WALL_H + r.uniform(.3, 1.2), r, flower=.45 if r.random() < .45 else 0)
            x = max(x, c1_)
    # generator box or a parked guard bike spot on the verge
    gates.append((pf.xz((g0 + g1) / 2, 0), (pf.xz((pu0 + pu1) / 2, 0))))
    if r.random() < .3:
        gens.append((pf, (g1 + .2, g1 + 1.8) if g1 + 1.8 < PW else (g0 - 1.8, g0 - .2)))
    P["kind"], P["style"] = "house", st["name"]
    meshes[f"{PREFIX}Plot_{i:02d}"] = m
    # Lumen stand-in for the house volume
    px = K.Mesh()
    pf2 = VK.PF(pf.o, pf.t, pf.n, 0)
    pf2.box(px, "concrete", hu0 + .4, hu1 - .4, hv0 + .4, hv1 - .4, VK.PL + .1, top - 1.2, lin(160, 150, 136), 1, bottom=True)
    proxies[f"{PREFIX}Proxy_{i:02d}"] = px
print({k_: sum(1 for P in plots if P.get("kind") == k_) for k_ in ("house", "empty", "site")}, "| styles:",
      {s_: sum(1 for P in plots if P.get("style", "").startswith(s_)) for s_ in ("modern", "stone", "eighties")})

# ------------------------------------------------------------------ street: asphalt, sandy verges, speed breakers
step = 2.0
ss = np.arange(-6, seg.length + 6, step)
for a_, b_ in zip(ss[:-1], ss[1:]):
    (pa, ta, na), (pb, tb, nb) = frame_at(a_), frame_at(b_)
    if a_ < 0:
        pa = pa + ta * a_
    if b_ > seg.length:
        pb = pb + tb * (b_ - seg.length)
    for d0, d1, mat, y0, y1, col in ((-HALF, HALF, "road", .04, .04, lin(120, 118, 114)),
                                     (HALF, WL + .05, "dust", .04, VK.P0, lin(206, 186, 150)), (-WL - .05, -HALF, "dust", .04, VK.P0, lin(206, 186, 150))):
        q = [pa + na * d0, pb + nb * d0, pb + nb * d1, pa + na * d1]
        ys = [y0 if abs(d0) == HALF else y1, y0 if abs(d0) == HALF else y1, y0 if abs(d1) == HALF else y1, y0 if abs(d1) == HALF else y1]
        if mat == "road":
            ys = [y0] * 4
        P3 = [np.array([v[0], y, v[1]]) for v, y in zip(q, ys)]
        ground.quad(mat, P3, np.array([0, 1.0, 0]), [(v[0], v[1]) for v in q], col, .55 if mat == "road" else .5, 0)
    for side in (1, -1):                                             # broken asphalt edge
        if rng.random() < .5:
            p0 = pa + na * side * (HALF - rng.uniform(0, .3))
            q = [p0, p0 + ta * rng.uniform(.6, 1.6), p0 + ta * .8 + na * side * .5, p0 + na * side * .45]
            ground.quad("dust", [np.array([v[0], .065, v[1]]) for v in q], np.array([0, 1.0, 0]), [(v[0], v[1]) for v in q], lin(170, 156, 130), .4, 0)
for sb in (62, 174):                                                 # speed breakers, painted stripes
    p, t, n = frame_at(sb)
    for k in range(-6, 6):
        f = K.Frame(ground, p + n * (k * .55), p + n * ((k + 1) * .55), t, 0)
        f.box("paint", 0, .55, .04, .14, -.35, .35, lin(230, 190, 40) if k % 2 else lin(30, 30, 30), .5, back=True)

# ------------------------------------------------------------------ poles: street lights one side, electric poles + wires the other
lights, epoles = [], []


def clear_of_gates(s, side, d):
    """move s forward until a pole at that spot does not stand in front of a gate"""
    for _ in range(12):
        p, t, n = frame_at(s)
        b = p + n * side * d
        if all(np.linalg.norm(b - g) > 3.4 and np.linalg.norm(b - q) > 1.4 for g, q in gates):
            return s
        s += 1.0
    return s
s = 14
while s < seg.length - 5:
    s = clear_of_gates(s, 1, WL - .45)
    p, t, n = frame_at(s)
    b = p + n * (WL - .45)
    B = np.array([b[0], .1, b[1]])
    tube(poles, "metal", B, B + VK.UP * 7.2, .09, .06, lin(150, 152, 150), .5, 0, 8)
    tip = B + VK.UP * 7.2 - np.array([n[0], 0, n[1]]) * 1.6 + VK.UP * .25
    tube(poles, "metal", B + VK.UP * 6.9, tip, .04, .04, lin(150, 152, 150), .5, 0, 6)
    hf = K.Frame(poles, tip[[0, 2]] - t * .25, tip[[0, 2]] + t * .25, -n, 0)
    hf.box("metal", 0, .5, tip[1] - .12, tip[1] + .02, -.35, .25, lin(70, 72, 72), .6, back=True)
    hf.box("glow", .05, .45, tip[1] - .13, tip[1] - .12, -.3, .2, lin(255, 240, 210), 1, back=True)
    lights.append(B)
    s += 33
s = 22
while s < seg.length - 4:
    s = clear_of_gates(s, -1, WL - .4)
    p, t, n = frame_at(s)
    b = p - n * (WL - .4)
    B = np.array([b[0], .1, b[1]])
    tube(poles, "concrete", B, B + VK.UP * 8.6, .14, .08, lin(176, 172, 162), .45, 0, 6)
    arm = K.Frame(poles, (B + VK.UP * 8.1)[[0, 2]] - n * .9, (B + VK.UP * 8.1)[[0, 2]] + n * .9, t, 0)
    arm.box("metal", 0, 1.8, 8.05, 8.15, -.05, .05, lin(80, 80, 78), .5, back=True)
    tops = [np.array([*(B + VK.UP * 8.18)[[0]], 8.18 + .1, *(B)[[2]]]) + np.array([n[0], 0, n[1]]) * o_ for o_ in (-.8, 0, .8)]
    epoles.append(tops)
    if len(epoles) == 3:                                             # one pole-mounted transformer
        tf = K.Frame(poles, b + t * .3 - n * .5, b + t * .3 + n * .5, t, 0)
        tf.box("metal", 0, 1.0, 5.2, 6.4, 0, .8, lin(110, 116, 112), .5, back=True)
        for k in range(3):
            tube(poles, "ceramic", tf.P(.2 + k * .3, 6.4, .4), tf.P(.2 + k * .3, 6.8, .4), .05, .03, lin(140, 90, 60), .7, 0, 6)
    s += 38
allp = [B[[0, 2]] for B in lights] + [T[1][[0, 2]] for T in epoles]
for pf, (a_, b_) in gens:                                            # generator boxes on the verge, not against a pole
    if min(np.linalg.norm(pf.xz((a_ + b_) / 2, -.8) - q) for q in allp) < 2.2:
        continue
    q = pf.face(clutter, "front", a_, b_, -1.2, -.4)
    q.box("metal", 0, q.L, VK.P0 - .1, 1.1, -.8, 0, lin(196, 196, 190), .5, back=True)
    q.box("metal", .1, .5, .4, .9, 0, .01, lin(40, 40, 40), .6)
    q.box("metal", q.L - .3, q.L - .1, 1.1, 1.5, -.5, -.3, lin(60, 60, 60), .5)          # exhaust
    q.rod("metal", (q.L - .2, P0_ := VK.P0, -.4), (q.L - .2, P0_, -2.5), .03, lin(30, 30, 30), .5)
for A, B in zip(epoles[:-1], epoles[1:]):
    for a_, b_ in zip(A, B):
        K.catenary(poles, a_, b_, rng.uniform(.5, .9), .012, rng)
for k, (pf, hu0, hu1, hv0, hv1, top) in enumerate(houses):          # service drops to some houses on the pole side
    near = min(epoles, key=lambda T: np.linalg.norm(T[1][[0, 2]] - pf.xz((hu0 + hu1) / 2, hv0)))
    d = np.linalg.norm(near[1][[0, 2]] - pf.xz((hu0 + hu1) / 2, hv0))
    if d < 22 and rng.random() < .6:
        K.catenary(poles, near[0] - VK.UP * .5, pf.P(hu0 + .4, hv0 - .05, top - 1.6), .6, .008, rng)

# ------------------------------------------------------------------ verge trees (placeholder canopies until the conocarpus / neem cards)
def blob(m, c, r, h, col, seed, size=.9, dens=1.0):
    rr = random.Random(seed)

    def smp():
        for _ in range(30):
            q = np.array([rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1)])
            if q @ q < 1 and q @ q > .25:
                return c + q * [r, h, r]
    VK.cards(m, rr, smp, c, int(dens * 40 * r * r * h), size, "foliage", col)
    for k in range(5):                                               # a few limbs into the crown
        a_ = c - VK.UP * h * .9
        b_ = c + np.array([rr.uniform(-r, r) * .6, rr.uniform(-.2, .5) * h, rr.uniform(-r, r) * .6])
        tube(m, "bark", a_, b_, .07, .03, lin(92, 80, 66), .6, 0, 5)


s = 8
while s < seg.length - 4:
    side = rng.choice((1, -1))
    p, t, n = frame_at(s)
    b = p + n * side * rng.uniform(4.4, 5.3)
    if not cross.is_empty and cross.contains(Point(*b)):
        s += 6
        continue
    B = np.array([b[0], .08, b[1]])
    if rng.random() < .55:                                           # conocarpus: tall narrow column
        h = rng.uniform(6, 9)
        tube(trees, "bark", B, B + VK.UP * 2.0, .12, .1, lin(96, 84, 70), .6, 0, 6)
        blob(trees, B + VK.UP * (2 + h / 2), rng.uniform(1.1, 1.6), h / 2, lin(*rng.choice(((52, 92, 40), (60, 100, 44)))), int(s), .6, 1.6)
    else:                                                            # neem: broad canopy
        h = rng.uniform(6.5, 8.5)
        tube(trees, "bark", B, B + VK.UP * 3.2, .22, .16, lin(92, 80, 66), .6, 0, 7)
        blob(trees, B + VK.UP * (3 + (h - 3) / 2), rng.uniform(2.8, 3.8), (h - 3) / 2 + .6, lin(*rng.choice(((80, 120, 56), (90, 126, 60)))), int(s), .95, 1.0)
    s += rng.uniform(9, 17)

meshes[f"{PREFIX}Ground"], meshes[f"{PREFIX}Poles"], meshes[f"{PREFIX}Clutter"], meshes[f"{PREFIX}TreesPreview"] = ground, poles, clutter, trees
meshes.update(proxies)

# ------------------------------------------------------------------ write
tot = 0
for name, m in meshes.items():
    if not m.ntris():
        continue
    w = GLBWriter()
    w.mesh(name, m.prims())
    w.write(OUT / f"{name}.glb")
    tot += m.ntris()
W_ = lambda g: [[float(x + O[0]), float(y + O[1])] for x, y in g.exterior.coords]
corr = seg.buffer(WL + PD + 1, cap_style="flat")
tw = json.loads((ROOT / "build/hero/towers/layout.json").read_text())["towers"]
layout = dict(origin=O.tolist(), half=HALF, prefix=PREFIX, meshes=sorted(meshes), clear=[W_(P["rect"].buffer(.5, join_style="mitre")) for P in plots],
              corridor=W_(corr), line=[[float(x + O[0]), float(y + O[1])] for x, y in seg.coords], lots=[], extras=[],
              originals=[W_(p) for p in polys if p.intersects(corr)],
              no_collision=[f"{PREFIX}Poles", f"{PREFIX}Clutter", f"{PREFIX}TreesPreview"], proxy_prefix=f"{PREFIX}Proxy", remove_setpieces=[],
              shots={"street": [20, 1.6, 1.7, 40, 0, 4.5, 24], "gate": [95, -2.6, 1.65, 6, -7.5, 2.0, 26], "lane": [150, 2.4, 1.7, 60, 0, 9, 30],
                     "corner": [40, -4.5, 1.7, 12, -9, 4, 24], "top": [125, -42, 48, 20, 8, 2, 22], "icon": [200, 0, 1.7, 400, 0, 120, 30]},
              preview_towers=[dict(glb=str(ROOT / f"build/hero/towers/{t['mesh']}.glb"), e=t["e"], s=t["s"], yaw=t["yaw"]) for t in tw if t["mesh"] == "TW_Icon"])
(OUT / "layout.json").write_text(json.dumps(layout, default=float))
print(f"{len(meshes)} meshes, {tot:,} triangles ->", OUT, "| OSM footprints used:", len(footprints_used))
