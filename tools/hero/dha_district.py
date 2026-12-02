"""DHA villa district around 27th Street: every residential lane within RADIUS of the centre gets 500 sq yd plots
(45 x 100 ft, cut square to its street), walls, gates, houses (villa_kit V1-V3), verges, poles, wires and trees.
OSM footprints set the house size where they exist; OSM misses many DHA houses, so other plots get a usual-size house.
Trees: Unreal's sample tree dressed with leaf twigs (tools/blender/tree_dress.py) as instances, conocarpus as leaf cards.
Output: build/hero/dha_district/*.glb + layout.json (positions in world.json metres: east, south).
Data (c) OpenStreetMap contributors (ODbL)."""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
import villa_kit as VK  # noqa: E402
import billboard_kit as BB
N_ADS_ = BB.N_ADS  # noqa: E402
import traffic_kit as TK  # noqa: E402
import props_place as PP  # noqa: E402
from kit import lin, tube  # noqa: E402

NAME, PREFIX = "dha_district", "DH_"
OUT = ROOT / "build" / "hero" / NAME
OUT.mkdir(parents=True, exist_ok=True)
for old in OUT.glob("*.glb"):
    old.unlink()
CENTRE, RADIUS = (-1150.0, 3250.0), 300.0
WL_OFF = 2.8                        # verge width between the carriageway and the boundary walls
PW, PD = 13.72, 30.48               # plot: 45 x 100 ft
SEED = 27
VEG = ROOT / "build/hero/vegetation"
UP = VK.UP

world = json.loads((ROOT / "build/unreal/world.json").read_text())
delta = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"]["clifton"]
ox, oz = world["origin"]["east"], world["origin"]["south"]
grid = C.Grid(C.load_config())
osm = json.loads((ROOT / "data/osm/karachi-clifton.json").read_text())
G = lambda p: (lambda e, n: (e - ox + delta[0], -n - oz + delta[1]))(*grid.en(p["lon"], p["lat"]))
O = np.array(CENTRE)
sh = lambda g: translate(g, -O[0], -O[1])
area = Point(0, 0).buffer(RADIUS)

HALFW = {"primary": 7.0, "secondary": 5.0, "tertiary": 4.5, "residential": 3.2, "living_street": 3.0, "unclassified": 3.2}
streets, polys = [], []
for el in osm["elements"]:
    t = el.get("tags", {})
    if el["type"] != "way" or "geometry" not in el:
        continue
    pts = [G(p) for p in el["geometry"]]
    if "highway" in t and t["highway"] in HALFW and len(pts) > 1:
        L = sh(LineString(pts))
        if L.distance(Point(0, 0)) < RADIUS + 60:
            w = t.get("width", "")
            half = 3.05 if w.startswith("20") else HALFW[t["highway"]]
            streets.append(dict(id=el["id"], name=t.get("name"), hw=t["highway"], line=L, half=half,
                                plots=t["highway"] in ("residential", "living_street", "unclassified") and L.length > 45))
    elif "building" in t and len(pts) > 3:
        p = Polygon(pts).buffer(0)
        if p.area > 20:
            polys.append(sh(p))
polys = [p for p in polys if p.distance(Point(0, 0)) < RADIUS + 40]
streets.sort(key=lambda s: (s["name"] != "27th Street", -s["line"].length))
roads_u = unary_union([s["line"].buffer(s["half"] + .4) for s in streets])
walls_u = unary_union([s["line"].buffer(s["half"] + WL_OFF - .25) for s in streets])
print(f"{len(streets)} streets ({sum(s['plots'] for s in streets)} with plots), {len(polys)} OSM buildings")


def frame_at(L, s):
    s = min(max(s, 0), L.length)
    a, b = L.interpolate(max(s - 1, 0)), L.interpolate(min(s + 1, L.length))
    t = np.array([b.x - a.x, b.y - a.y])
    t /= np.linalg.norm(t) + 1e-9
    p = L.interpolate(s)
    return np.array([p.x, p.y]), t, np.array([-t[1], t[0]])


rng = random.Random(SEED)
meshes, proxies = {}, {}


def put_cell(store, prefix, rect, m):
    """plots are merged per 60 m cell: far fewer actors / files, still small enough to stream"""
    key = f"{prefix}_{int(rect.centroid.x // 60) + 20:02d}_{int(rect.centroid.y // 60) + 20:02d}"
    dst = store.setdefault(key, K.Mesh())
    for src, d in ((m.q, dst.q), (m.t, dst.t)):
        for mat, lst in src.items():
            d.setdefault(mat, []).extend(lst)
ground, poles, clutter, conoc = K.Mesh(), K.Mesh(), K.Mesh(), K.Mesh()
plots, houses, gates, gens, instances = [], [], [], [], []
street_props = []
taken = []

# ------------------------------------------------------------------ plots, square to their street, never overlapping
for si, S in enumerate(streets):
    if not S["plots"]:
        continue
    L, WL = S["line"], S["half"] + WL_OFF
    for side in (1, -1):
        s = 2.0 + (rng.random() * 6 if si else (0 if side == 1 else 6.5))
        while s + PW < L.length - 2:
            mid, t, perp = frame_at(L, s + PW / 2)
            n = perp * side
            o = mid - t * PW / 2 + n * WL
            pf = VK.PF(o, t, n, rng.random())
            rect = Polygon([pf.xz(0, 0), pf.xz(PW, 0), pf.xz(PW, PD), pf.xz(0, PD)])
            core = rect.buffer(-.4)
            if not area.contains(rect.centroid) or core.intersects(walls_u) or any(core.intersects(q) for q in taken[-80:]) \
                    or any(core.intersects(q) for q in taken if q.distance(rect) < 1):
                s += 3.0
                continue
            taken.append(rect)
            plots.append(dict(street=si, side=side, s=s, pf=pf, rect=rect))
            s += PW
n_pl = len(plots)
print(n_pl, "plots")
order = list(range(n_pl))
rng.shuffle(order)
kind = {}
for k_, i in enumerate(order[:max(3, n_pl // 12)]):
    kind[i] = "site" if k_ % 3 == 1 else "empty"

wsum = {"V1": .4, "V2": .3, "V3": .3}
last = {}
for i, P in enumerate(plots):
    pf, rect, side = P["pf"], P["rect"], P["side"]
    m = K.Mesh()
    r = random.Random(SEED * 1000 + i)
    k = kind.get(i, "house")
    pf.flat(m, "slabs", .1, PW - .1, -.03, PD - VK.WALL_T, VK.P0, lin(214, 206, 192), .7)
    nxt = plots[i + 1] if i + 1 < n_pl else None
    right_wall = nxt is None or nxt["street"] != P["street"] or nxt["side"] != side or abs(nxt["s"] - P["s"] - PW) > .5
    if k in ("empty", "site"):
        (VK.empty_plot if k == "empty" else VK.building_site)(m, pf, r, PW, PD)
        pf.flat(m, "verge", .05, PW - .05, 0, PD - VK.WALL_T, VK.P0 + .005, lin(236, 226, 210), .6)
        if k == "site":
            pf.box(m, "plasterold", 0, PW, PD - VK.WALL_T, PD, 0, VK.WALL_H + .1, lin(206, 200, 188), .5, sides="front back")
        P["kind"] = k
        put_cell(meshes, f"{PREFIX}Block", rect, m)
        continue
    key = (P["street"], side)
    fams = [f for f in wsum if f != last.get(key)]
    fam = r.choices(fams, [wsum[f] for f in fams])[0]
    last[key] = fam
    st = r.choice(VK.STYLES[fam])
    inside = [p for p in polys if rect.contains(p.centroid)]
    if inside:
        p = max(inside, key=lambda q: q.area)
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
    runs, (g0, g1), (pu0, pu1) = VK.boundary(m, pf, st, r, PW, PD, gate_u, left=True, right=right_wall)
    top = VK.house(m, pf, st, r, hu0, hu1, hv0, hv1, porch)
    houses.append((pf, hu0, hu1, hv0, hv1, top))
    d0, d1 = min(g0, hu0 + (0 if porch == "left" else hu1 - hu0 - 5.6)), max(g1, hu0 + (5.6 if porch == "left" else hu1 - hu0))
    pf.flat(m, "slabs", d0, d1, VK.WALL_T, hv0 - .1, VK.P0 + .01, lin(*r.choice(((200, 192, 178), (172, 160, 146), (150, 146, 140)))), .75)
    lawn = (d1 + .3, PW - .3) if porch == "left" else (.3, d0 - .3)
    guard = r.random() < .65
    gr0 = pu1 + .25 if pu0 > g0 else pu0 - 2.25
    if lawn[1] - lawn[0] > 1:
        pf.flat(m, "lawn", lawn[0], lawn[1], VK.WALL_T + 1.1, hv0 - .3, VK.P0 + .02, lin(*r.choice(((92, 116, 56), (110, 120, 64), (124, 118, 70)))), .8)
        if r.random() < .5:                                              # a palm or a small neem in the front yard
            c = pf.xz((lawn[0] + lawn[1]) / 2, (VK.WALL_T + hv0) / 2)
            instances.append(dict(glb=str(VEG / r.choice(("TR_Neem_A.glb", "TR_Neem_B.glb"))), e=c[0] + O[0], s=c[1] + O[1], yaw=r.uniform(0, 360), scale=r.uniform(.45, .6), kind="tree"))
    if guard:
        VK.guard_room(m, pf, gr0, r, st["bwcol"] if st["bwall"] != "cslab" else lin(230, 226, 216))
    for u0, u1 in runs:
        cut = [(gr0 - .1, gr0 + 2.1)] if guard else []
        x = u0
        for c0_, c1_ in cut + [(u1, u1)]:
            if c0_ > x + .8 and c0_ <= u1 + .01:
                VK.hedge(m, pf, x + .1, min(c0_, u1) - .1, VK.WALL_T + .05, VK.WALL_H + r.uniform(.3, 1.2), r, flower=.45 if r.random() < .45 else 0)
            x = max(x, c1_)
    gates.append((pf.xz((g0 + g1) / 2, 0), pf.xz((pu0 + pu1) / 2, 0)))
    if r.random() < .3:
        gens.append((pf, (g1 + .2, g1 + 1.8) if g1 + 1.8 < PW else (g0 - 1.8, g0 - .2)))
    street_props.append(dict(pf=pf, st=st["name"], g0=g0, g1=g1, pu0=pu0, pu1=pu1, guard=guard, gr0=gr0, r=random.Random(SEED * 7 + i)))
    P["kind"], P["style"] = "house", st["name"]
    put_cell(meshes, f"{PREFIX}Block", rect, m)
    px = K.Mesh()
    VK.PF(pf.o, pf.t, pf.n, 0).box(px, "concrete", hu0 + .4, hu1 - .4, hv0 + .4, hv1 - .4, VK.PL + .1, top - 1.2, lin(160, 150, 136), 1, bottom=True)
    put_cell(proxies, f"{PREFIX}Proxy", rect, px)
print({k_: sum(1 for P in plots if P.get("kind") == k_) for k_ in ("house", "empty", "site")}, "| styles:",
      {s_: sum(1 for P in plots if P.get("style", "").startswith(s_)) for s_ in ("modern", "stone", "eighties")})

# ------------------------------------------------------------------ streets: asphalt, sandy verges, speed breakers
for si, S in enumerate(streets):
    L, HALF, WL = S["line"], S["half"], S["half"] + WL_OFF
    y_r = .04 + si * .0015                                               # crossings: no two road surfaces at one height
    ss = list(np.arange(0, L.length, 2.0)) + [L.length]
    for a_, b_ in zip(ss[:-1], ss[1:]):
        (pa, ta, na), (pb, tb, nb) = frame_at(L, a_), frame_at(L, b_)
        if not area.buffer(50).contains(Point(*pa)):
            continue
        for d0, d1, mat, y0, y1, col in ((-HALF, HALF, "road", y_r, y_r, lin(120, 118, 114)),
                                         (HALF, WL + .05, "verge", y_r, VK.P0, lin(236, 226, 210)), (-WL - .05, -HALF, "verge", y_r, VK.P0, lin(236, 226, 210))):
            q = [pa + na * d0, pb + nb * d0, pb + nb * d1, pa + na * d1]
            ys = [y0 if abs(d) <= HALF + 1e-6 else y1 for d in (d0, d0, d1, d1)]
            if mat == "verge":                                           # verges stop where another road crosses
                if roads_u.difference(L.buffer(HALF + .4)).contains(Point(*((q[0] + q[2]) / 2))):
                    continue
            ground.quad(mat, [np.array([v[0], y, v[1]]) for v, y in zip(q, ys)], np.array([0, 1.0, 0]), [(v[0], v[1]) for v in q], col, .55 if mat == "road" else .5, 0)
    if S["plots"] and L.length > 120:
        for sb in (L.length * .3, L.length * .72):
            p, t, n = frame_at(L, sb)
            for k in range(-6, 6):
                if abs(k * .55) > HALF:
                    continue
                f = K.Frame(ground, p + n * (k * .55), p + n * ((k + 1) * .55), t, 0)
                f.box("paint", 0, .55, y_r, y_r + .1, -.35, .35, lin(230, 190, 40) if k % 2 else lin(30, 30, 30), .5, back=True)


def clear_of(b):
    return all(np.linalg.norm(b - g) > 3.4 and np.linalg.norm(b - q) > 1.4 for g, q in gates) and not roads_u.contains(Point(*b))


# ------------------------------------------------------------------ poles: lights one side, electric poles + wires the other
lights, epoles_all = [], []
for si, S in enumerate(streets):
    if not S["plots"]:
        continue
    L, WL = S["line"], S["half"] + WL_OFF
    s = 10
    while s < L.length - 5:
        p, t, n = frame_at(L, s)
        b = p + n * (WL - .45)
        if area.contains(Point(*b)) and clear_of(b):
            B = np.array([b[0], .1, b[1]])
            # the game's own street light (TRELLIS model used for all city street lights), arm over the road
            instances.append(dict(glb=str(ROOT / "build/unreal/props/SM_StreetLight.glb"), e=b[0] + O[0], s=b[1] + O[1], y=.1,
                                  yaw=math.degrees(math.atan2(-n[1], -n[0])), scale=1.0, kind="light"))
            lights.append(B)
            s += 33
        else:
            s += 2
    s, ep = 18, []
    while s < L.length - 4:
        p, t, n = frame_at(L, s)
        b = p - n * (WL - .4)
        if area.contains(Point(*b)) and clear_of(b):
            B = np.array([b[0], .1, b[1]])
            tube(poles, "concrete", B, B + UP * 8.6, .14, .08, lin(176, 172, 162), .45, 0, 6)
            arm = K.Frame(poles, (B + UP * 8.1)[[0, 2]] - n * .9, (B + UP * 8.1)[[0, 2]] + n * .9, t, 0)
            arm.box("metal", 0, 1.8, 8.05, 8.15, -.05, .05, lin(80, 80, 78), .5, back=True)
            ep.append([B + UP * 8.28 + np.array([n[0], 0, n[1]]) * o_ for o_ in (-.8, 0, .8)])
            if len(ep) % 4 == 2:
                tf = K.Frame(poles, b + t * .3 - n * .5, b + t * .3 + n * .5, t, 0)
                tf.box("metal", 0, 1.0, 5.2, 6.4, 0, .8, lin(110, 116, 112), .5, back=True)
                for k in range(3):
                    tube(poles, "ceramic", tf.P(.2 + k * .3, 6.4, .4), tf.P(.2 + k * .3, 6.8, .4), .05, .03, lin(140, 90, 60), .7, 0, 6)
            s += 38
        else:
            s += 2
    for A, B in zip(ep[:-1], ep[1:]):
        if np.linalg.norm(A[1] - B[1]) < 60:
            for a_, b_ in zip(A, B):
                K.catenary(poles, a_, b_, rng.uniform(.5, .9), .012, rng)
    epoles_all += ep
for pf, hu0, hu1, hv0, hv1, top in houses:                              # service drops
    if not epoles_all:
        break
    near = min(epoles_all, key=lambda T: np.linalg.norm(T[1][[0, 2]] - pf.xz((hu0 + hu1) / 2, hv0)))
    if np.linalg.norm(near[1][[0, 2]] - pf.xz((hu0 + hu1) / 2, hv0)) < 24 and rng.random() < .55:
        K.catenary(poles, near[0] - UP * .5, pf.P(hu0 + .4, hv0 - .05, top - 1.6), .6, .008, rng)
allp = [B[[0, 2]] for B in lights] + [T[1][[0, 2]] for T in epoles_all]
for pf, (a_, b_) in gens:
    c = pf.xz((a_ + b_) / 2, -.85)
    if allp and min(np.linalg.norm(c - q) for q in allp) < 2.2:
        continue
    PP.put(instances, "cl-generator", O, c, -pf.n, ground=VK.P0)
for sp in street_props:                                  # gas meters, dustbins, planters, AC on guard rooms
    pf, r = sp["pf"], sp["r"]
    if r.random() < .45:
        PP.put(instances, "cl-gas-riser", O, pf.xz(sp["pu1"] + 1.15 if sp["pu1"] + 1.4 < PW else sp["pu0"] - .9, -.08), -pf.n, ground=VK.P0)
    if r.random() < .35:
        u = sp["pu0"] - .8 if sp["pu0"] > 1.2 else sp["pu1"] + .8
        c = pf.xz(u, -.7)
        if not allp or min(np.linalg.norm(c - q) for q in allp) > 1.5:
            PP.put(instances, "cl-dustbin", O, c, -pf.n, ground=VK.P0)
    if sp["st"].startswith(("modern", "stone")) and r.random() < .4:
        for u in (sp["g0"] - 1.1, sp["g1"] + 1.1):
            if .5 < u < PW - .5:
                PP.put(instances, "cl-planter", O, pf.xz(u, -.65), -pf.n, ground=VK.P0)
    if sp["guard"] and r.random() < .5:
        PP.put(instances, "cl-ac-split", O, pf.xz(sp["gr0"] + 1.0, VK.WALL_T + 2.32), pf.n, ground=1.5)
for si, S in enumerate(streets):                         # street-name signs at both ends of every lane
    if not S["plots"] or S["line"].length < 60:
        continue
    for s_, side in ((5.0, 1), (S["line"].length - 5.0, -1)):
        p, t, n = frame_at(S["line"], s_)
        c = p + n * side * (S["half"] + 1.0)
        if area.contains(Point(*c)) and not roads_u.contains(Point(*c)):
            PP.put(instances, "cl-street-sign", O, c, t * (1 if s_ < 10 else -1), ground=VK.P0)
for J, legs in TK.find_junctions([(S_["line"], S_["half"], S_["hw"]) for S_ in streets], area):   # pushed-aside barriers at junctions
    for v, h in legs[:2]:
        v = np.asarray(v); n = np.array([-v[1], v[0]])
        PP.put(instances, "cl-barrier", O, J + v * (h + 12) + n * (h + .3), v, ground=.04)

# ------------------------------------------------------------------ verge trees: Unreal-based neem instances + conocarpus columns
def conocarpus(m, B, h, r_, seed):
    rr = random.Random(seed)
    tube(m, "bark", B, B + UP * 1.6, .11, .09, lin(96, 84, 70), .6, 0, 6)
    c = B + UP * (1.4 + h / 2)
    for k in range(6):                                                   # a few stems inside the column
        a_ = B + UP * 1.4
        b_ = c + np.array([rr.uniform(-r_, r_) * .5, rr.uniform(-.1, .45) * h, rr.uniform(-r_, r_) * .5])
        tube(m, "bark", a_, b_, .05, .02, lin(92, 80, 66), .6, 0, 5)

    def smp():
        for _ in range(30):
            q = np.array([rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1)])
            if q @ q < 1:
                return c + q * [r_, h / 2, r_]
    VK.cards(m, rr, smp, c, int(55 * r_ * r_ * h), .75, "conoc", lin(215, 225, 205))


for si, S in enumerate(streets):
    if not S["plots"]:
        continue
    L, WL = S["line"], S["half"] + WL_OFF
    s = rng.uniform(4, 10)
    while s < L.length - 4:
        side = rng.choice((1, -1))
        p, t, n = frame_at(L, s)
        b = p + n * side * (WL - rng.uniform(.8, 1.4))
        if not area.contains(Point(*b)) or not clear_of(b) or (allp and min(np.linalg.norm(b - q) for q in allp) < 3):
            s += 4
            continue
        B = np.array([b[0], .08, b[1]])
        if rng.random() < .5:
            conocarpus(conoc, B, rng.uniform(5.5, 8.5), rng.uniform(1.0, 1.5), int(s * 13 + si))
        else:
            instances.append(dict(glb=str(VEG / rng.choice(("TR_Neem_A.glb", "TR_Neem_B.glb"))), e=b[0] + O[0], s=b[1] + O[1], yaw=rng.uniform(0, 360), scale=rng.uniform(.62, .85), kind="tree"))
        s += rng.uniform(10, 18)

# base ground under everything (gaps between back-to-back plots, corners): sandy, a little below the verges
for x in np.arange(-RADIUS, RADIUS, 20.0):
    for z in np.arange(-RADIUS, RADIUS, 20.0):
        if area.buffer(20).intersects(Point(x + 10, z + 10)):
            q = [np.array([x, .03, z]), np.array([x + 20, .03, z]), np.array([x + 20, .03, z + 20]), np.array([x, .03, z + 20])]
            ground.quad("verge", q, np.array([0, 1.0, 0]), [(v[0], v[2]) for v in q], lin(226, 214, 196), .45, 0)
bb, used, kk, faces = K.Mesh(), [], 0, []                                          # billboards along the main roads round the lanes
for S in streets:
    if S["hw"] not in ("secondary", "primary", "tertiary") or S["line"].length < 80:
        continue
    L = S["line"]
    for s_ in np.arange(25, L.length - 15, 70):
        p, t, n = frame_at(L, s_)
        b = p + n * (S["half"] + 4.2)
        if not area.contains(Point(*b)) or roads_u.buffer(1).contains(Point(*b)) or any(q.buffer(2).contains(Point(*b)) for q in taken) \
                or any(np.linalg.norm(b - u) < 50 for u in used):
            continue
        BB.unipole(bb, b, t, H=9.5, W=10.0, Hp=3.4, k_front=BB.PARTY_QM if kk == 0 else kk % N_ADS_, k_back=(kk + 2) % N_ADS_, vee=40 if kk % 3 == 1 else 0)
        used.append(b); faces.append((b, t)); kk += 1
print(kk, "billboards")
sig = K.Mesh()
juncs = TK.find_junctions([(S["line"], S["half"], S["hw"]) for S in streets], area, kinds=("primary", "secondary", "tertiary"))
for J, legs in juncs:
    TK.junction(sig, J, legs, rng)
print(len(juncs), "signalled junctions")
meshes[f"{PREFIX}Signals"] = sig
meshes[f"{PREFIX}Billboards"] = bb
meshes[f"{PREFIX}Ground"], meshes[f"{PREFIX}Poles"], meshes[f"{PREFIX}Clutter"], meshes[f"{PREFIX}Conocarpus"] = ground, poles, clutter, conoc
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
S27 = streets[0]["line"]
tw = json.loads((ROOT / "build/hero/towers/layout.json").read_text())["towers"]
seg = [list(S27.interpolate(d).coords[0]) for d in np.linspace(S27.length - 30, max(S27.length - 290, 0), 30)]   # 27th Street, walking NW
layout = dict(origin=O.tolist(), half=3.2, prefix=PREFIX, meshes=sorted(meshes), clear=[W_(P["rect"].buffer(.5, join_style="mitre")) for P in plots],
              corridor=W_(area), line=[[float(x + O[0]), float(y + O[1])] for x, y in seg], lots=[], extras=[],
              originals=[W_(p) for p in polys if p.intersects(area)], instances=instances,
              no_collision=[f"{PREFIX}Poles", f"{PREFIX}Clutter", f"{PREFIX}Conocarpus", f"{PREFIX}Signals"], proxy_prefix=f"{PREFIX}Proxy", remove_setpieces=[],
              shots={"street": [20, 1.6, 1.7, 40, 0, 4.5, 24], "gate": [95, -2.6, 1.65, 6, -7.5, 2.0, 26], "lane": [150, 2.4, 1.7, 60, 0, 9, 30],
                     "corner": [40, -4.5, 1.7, 12, -9, 4, 24], "top": [125, -90, 110, 60, 20, 2, 20], "drone": [60, -40, 35, 140, 0, 6, 24]},
              preview_towers=[dict(glb=str(ROOT / f"build/hero/towers/{t['mesh']}.glb"), e=t["e"], s=t["s"], yaw=t["yaw"]) for t in tw if t["mesh"] == "TW_Icon"])
layout["cams"] = [dict(name=f"billboard{i}", pos=[u[0] + t_[0] * 30 + t_[1] * 6 + O[0], u[1] + t_[1] * 30 - t_[0] * 6 + O[1], 3.0], target=[u[0] + O[0], u[1] + O[1], 10.5], lens=26) for i, (u, t_) in enumerate(faces[:2])]
(OUT / "layout.json").write_text(json.dumps(layout, default=float))
print(f"{len(meshes)} meshes, {tot:,} triangles, {len(instances)} tree instances ->", OUT)
