"""Street people for every area -> ~/UnrealBuild/Jinnistan/Source/Jinnistan/JinnistanCrowdData.inc (AJinnistanCrowd
spawns the area you are in, within 350 m of its centre, and clears it when you leave).
  Burns Road     tools/city/npc_burns.py (pavement lanes, shop workers, tea makers, talking groups)
  Saddar, Empress Market, Mazar-e-Quaid, Clifton, Sea View
                 the OSM roads within 230 m of the fast-travel point (tools/city/dress_common.py, world metres):
                 car roads -> two lanes on each pavement (w/2 + 1.7 m and + 2.4 m, opposite ways), footways and
                 pedestrian streets -> two lanes on the path itself; talking groups and people standing at the
                 shop fronts along the same roads
  Green Valley   the dirt path down to the lake (valley.json), strollers both ways, groups by the benches and jetties
The airport has no street data near its travel point, so it gets no crowd yet.
  tools/.venv/bin/python tools/city/npc_areas.py"""
import json
import math
import random
import runpy
import sys
from pathlib import Path
import numpy as np
from shapely.geometry import LineString, Point
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "city"))
OUT = Path.home() / "UnrealBuild" / "Jinnistan" / "Source" / "Jinnistan" / "JinnistanCrowdData.inc"
rng = random.Random(11)
CAR = {"residential", "tertiary", "secondary", "primary", "service", "unclassified", "living_street", "tertiary_link",
       "secondary_link", "primary_link"}
FOOT = {"footway", "pedestrian", "path"}
PLACES = {"Saddar": (-200640, -143630), "Empress Market": (-143866, -209606), "Mazar-e-Quaid": (-99221, -454220),
          "Clifton": (-191620, 227130), "Sea View": (-58020, 657410)}
areas = []                                        # (name, cx, cy, lanes[[pts(x,y,z), dir]], spots[(x,y,z,yaw,kind,group)], walkers)
props = {}                                        # area name -> [(vehicle id, x, y, yaw)]  parked at the road edge
VEH = ["VO_Truck", "VO_DecoTruck", "VO_DecoBus", "VO_Bike", "VO_Bike"]


def police_post(name, line, w, d, spots):
    """police car at the kerb + two Sindh policemen beside it, watching the street (Kind 3)"""
    a = np.array(line.interpolate(d).coords[0]); b = np.array(line.interpolate(min(d + 2, line.length)).coords[0])
    t = (b - a) / max(np.linalg.norm(b - a), 1e-6); n = np.array([-t[1], t[0]])
    car = a + n * (w / 2 - 1.2)
    props.setdefault(name, []).append(("VO_PoliceCar", float(car[0]), float(car[1]), math.degrees(math.atan2(t[1], t[0]))))
    for k, off in enumerate((-1.2, 1.6)):
        q = a + n * (w / 2 + 1.4) + t * off
        spots.append((float(q[0]), float(q[1]), 0.0, math.degrees(math.atan2(-n[1], -n[0])) + (25 if k else -20), 3, -1))


def park(name, line, w, k):
    for _ in range(k):
        d = rng.uniform(10, line.length - 10); side = rng.choice((-1, 1))
        a = np.array(line.interpolate(d).coords[0]); b = np.array(line.interpolate(min(d + 2, line.length)).coords[0])
        t = (b - a) / max(np.linalg.norm(b - a), 1e-6); n = np.array([-t[1], t[0]]) * side
        v = rng.choice(VEH)
        q = a + n * (w / 2 - (0.6 if v == "VO_Bike" else 1.5))
        yaw = math.degrees(math.atan2(t[1], t[0])) + (0 if side > 0 else 180) + (rng.uniform(-35, 35) if v == "VO_Bike" else 0)
        props.setdefault(name, []).append((v, float(q[0]), float(q[1]), yaw))


def sample(line, off, step=2.0):
    """points every 2 m along line, offset sideways (left of travel = +)"""
    n = max(2, int(line.length / step) + 1)
    pts = []
    for k in range(n):
        d = min(k * step, line.length)
        a = np.array(line.interpolate(max(d - .5, 0)).coords[0]); b = np.array(line.interpolate(min(d + .5, line.length)).coords[0])
        t = (b - a) / max(np.linalg.norm(b - a), 1e-6)
        p = np.array(line.interpolate(d).coords[0]) + np.array([-t[1], t[0]]) * off
        pts.append(p)
    return pts


# ---------------------------------------------------------------- Burns Road (existing generator)
B = runpy.run_path(str(ROOT / "tools" / "city" / "npc_burns.py"))
bl = [[[(float(p[0]), float(p[1]), 0.0) for p in pts], d] for pts, d in B["lanes"]]
bs = [(float(p[0]), float(p[1]), 0.0, yaw, kind, -1) for p, yaw, kind in B["workers"][:11]]
bs += [(float(p[0]), float(p[1]), 0.0, yaw, 1, g) for p, yaw, g in B["groups"] if g < 5]
c = B["line"].interpolate(.5, normalized=True).coords[0]
police_post("Burns Road", B["line"], 9.4, B["line"].length * .3, bs)
park("Burns Road", B["line"], 9.4, 4)
areas.append(("Burns Road", c[0], c[1], bl, bs, 12))

# ---------------------------------------------------------------- city areas from the road network
import dress_common as D  # noqa: E402
W = D.World()
for name, (x, y) in PLACES.items():
    e, s = x / 100, y / 100
    ctr = Point(e, s); disc = ctr.buffer(230)
    pieces = []
    for ch in W.chunks.values():
        if abs(ch["east"] + D.CS / 2 - e) > D.CS / 2 + 250 or abs(ch["south"] + D.CS / 2 - s) > D.CS / 2 + 250:
            continue
        for ln, hw, w, ow, _ in W.chunk_roads(ch):
            if hw not in CAR and hw not in FOOT:
                continue
            g = ln.intersection(disc)
            for part in getattr(g, "geoms", [g]):
                if part.geom_type == "LineString" and part.length > 35:
                    pieces.append((part, hw, w))
    # merge duplicates from neighbouring chunks: keep a piece only if it is not mostly on top of a longer one
    pieces.sort(key=lambda r: -r[0].length)
    keep = []
    for p in pieces:
        if all(p[0].buffer(1.5).intersection(q[0]).length < .5 * p[0].length for q in keep):
            keep.append(p)
    foot_first = name == "Mazar-e-Quaid"
    keep.sort(key=lambda r: (-(r[1] in FOOT) if foot_first else (r[1] in FOOT), -r[0].length))
    keep = keep[:7]
    lanes, spots, gid = [], [], 0
    taken = []
    for line, hw, w in keep:
        if hw in FOOT:
            sides = [(-.45, .45)]
        else:
            o = w / 2 + 1.7
            sides = [(o, o + .7), (-o, -o - .7)]
        for o1, o2 in sides:
            lanes.append([[(*p, 0.0) for p in sample(line, o1)], 1])
            lanes.append([[(*p, 0.0) for p in sample(line, o2)], -1])
        # talking groups and people standing at the shop fronts along this road
        for _ in range(3):
            d = rng.uniform(8, line.length - 8)
            side = rng.choice((-1, 1))
            off = (2.6 if hw in FOOT else w / 2 + 2.6) * side
            p = sample(LineString([line.interpolate(d - 1).coords[0], line.interpolate(d + 1).coords[0]]), off)[1]
            if any(math.hypot(p[0] - q[0], p[1] - q[1]) < 9 for q in taken):
                continue
            taken.append(p)
            if rng.random() < .45:                                       # one person standing, watching the street
                a = np.array(line.interpolate(d).coords[0])
                spots.append((float(p[0]), float(p[1]), 0.0, math.degrees(math.atan2(a[1] - p[1], a[0] - p[0])), 0, -1))
                continue
            n = rng.choice((2, 2, 3, 3, 4)); a0 = rng.uniform(0, 2 * math.pi)
            for m in range(n):
                a = a0 + 2 * math.pi * m / n + rng.uniform(-.25, .25)
                q = p + np.array([math.cos(a), math.sin(a)]) * (.62 + .08 * n)
                spots.append((float(q[0]), float(q[1]), 0.0, math.degrees(math.atan2(p[1] - q[1], p[0] - q[0])) + rng.uniform(-12, 12), 1, gid))
            gid += 1
    cars = [r for r in keep if r[1] in CAR and r[0].length > 60]
    if cars:
        police_post(name, cars[0][0], cars[0][2], cars[0][0].length * .4, spots)
        for line, hw, w in cars[:3]:
            park(name, line, w, 2)
    areas.append((name, e, s, lanes, spots, min(14, max(6, len(lanes)))))

# ---------------------------------------------------------------- Green Valley: the lake path
import valley_kit as VK  # noqa: E402
T = VK.Terrain(); M = T.m; CX, CZ = M["centre"]
path = LineString(M["path"])
vl = []
for o, d in ((-.55, 1), (.55, -1)):
    pts = sample(path, o)
    vl.append([[(CX + p[0], CZ + p[1], float(T.h(p[0], p[1])) * 100 / 100) for p in pts], d])
vs, gid = [], 0
J = json.loads((VK.V / "jetties.json").read_text())
for (x, z) in [(-215, 186), (5, 218), (-120, 160), (-300, 260)] + [(j["at"][0] + j["dir"][0] * (j["L"] - 2), j["at"][1] + j["dir"][1] * (j["L"] - 2)) for j in J]:
    n = rng.choice((2, 3, 3))
    a0 = rng.uniform(0, 2 * math.pi)
    for m in range(n):
        a = a0 + 2 * math.pi * m / n
        qx, qz = x + math.cos(a) * .8, z + math.sin(a) * .8
        y = max(float(T.h(qx, qz)), M["wl"] + .55)                       # on the jetty deck when over the water
        vs.append((CX + qx, CZ + qz, y, math.degrees(math.atan2(z - qz, x - qx)), 1, gid))
    gid += 1
areas.append(("Green Valley", CX - 200, CZ + 150, vl, vs, 10))

# ---------------------------------------------------------------- write the table (Unreal cm)
L, S, A = [], [], []
lane_rows = []
for name, cx, cy, lanes, spots, walkers in areas:
    ls, ss = len(lane_rows), len(S)
    for pts, d in lanes:
        lane_rows.append((len(L), len(pts), d))
        L += pts
    S += [(x, y, z, yaw, k, g + 100 * len(A) if g >= 0 else -1) for x, y, z, yaw, k, g in spots]
    A.append((name, cx, cy, ls, len(lanes), ss, len(spots), walkers))
    assert ls % 2 == 0
f = lambda v: f"{v:.1f}f"
out = ["// generated by tools/city/npc_areas.py - street people per area (Unreal cm: X east, Y south, Z up; Z 0 = city ground)",
       "static const FVector3f GCrowdLanePts[] = {"]
for k in range(0, len(L), 6):
    out.append("\t" + ", ".join(f"FVector3f({f(x * 100)}, {f(y * 100)}, {f(z * 100)})" for x, y, z in L[k:k + 6]) + ",")
out += ["};", "struct FCrowdLane { int32 Start, Num, Dir; };", "static const FCrowdLane GCrowdLanes[] = {"]
out += [f"\t{{{a}, {b}, {c}}}," for a, b, c in lane_rows]
out += ["};", "struct FCrowdSpot { float X, Y, Z, Yaw; int32 Kind; int32 Group; };   // Kind 0 standing / shop worker, 1 talker, 2 tea maker",
        "static const FCrowdSpot GCrowdSpots[] = {"]
out += [f"\t{{{f(x * 100)}, {f(y * 100)}, {f(z * 100)}, {yaw:.1f}f, {k}, {g}}}," for x, y, z, yaw, k, g in S]
out += ["};", "struct FCrowdProp { const TCHAR* Mesh; float X, Y, Yaw; int32 Area; };   // parked vehicles (Content/Jinnistan/Vehicles)",
        "static const FCrowdProp GCrowdProps[] = {"]
out += [f"\t{{TEXT(\"{v}\"), {f(x * 100)}, {f(y * 100)}, {yaw:.1f}f, {ai}}}," for ai, a_ in enumerate(A) for v, x, y, yaw in props.get(a_[0], [])]
out += ["};", "struct FCrowdArea { const TCHAR* Name; float X, Y; int32 LaneStart, LaneNum, SpotStart, SpotNum, Walkers; };",
        "static const FCrowdArea GCrowdAreas[] = {"]
out += [f"\t{{TEXT(\"{n}\"), {f(cx * 100)}, {f(cy * 100)}, {a}, {b}, {c}, {d}, {w}}}," for n, cx, cy, a, b, c, d, w in A]
out += ["};", ""]
OUT.write_text("\n".join(out))
for n, cx, cy, a, b, c, d, w in A:
    print(f"[npc-areas] {n:15s} lanes {b:>2}  standing/talking {d:>3}  walkers {w}  vehicles {len(props.get(n, []))}")
print(f"[npc-areas] {len(L):,} lane points -> {OUT}")
