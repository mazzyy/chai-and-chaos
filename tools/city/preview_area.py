"""Offline check of the 3D facades on one block: bakes the planned units (build/city/plan_area.json) and the old chunk
meshes around them into build/city/preview/, writes layout.json with cameras, then tools/hero/preview.py renders it.
  tools/.venv/bin/python tools/city/preview_area.py e0,s0,e1,s1 [--old]     (--old: chunk meshes only = "before")"""
import json
import math
import shutil
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "city"), str(ROOT / "tools" / "unreal")]
import export_for_unreal as E  # noqa: E402
import modules as M  # noqa: E402
import walls as WL  # noqa: E402

area = [float(x) for x in sys.argv[1].split(",")]
OLD = "--old" in sys.argv
OUT = ROOT / "build" / "city" / ("preview_old" if OLD else "preview")
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
O = ((area[0] + area[2]) / 2, (area[1] + area[3]) / 2)
plan = json.loads((ROOT / "build" / "city" / "plan_area.json").read_text())
world = json.loads((WL.U / "world.json").read_text())


def unit_prims(name, cache={}):
    if name not in cache:
        j, blob = E.read_glb(M.OUT / f"{name}.glb")
        out = []
        for p in j["meshes"][0]["primitives"]:
            at = p["attributes"]
            out.append(dict(mat=j["materials"][p["material"]]["name"], pos=E.accessor(j, blob, at["POSITION"]).astype(np.float64),
                            nrm=E.accessor(j, blob, at["NORMAL"]).astype(np.float64), uv0=E.accessor(j, blob, at["TEXCOORD_0"]),
                            uv1=E.accessor(j, blob, at["TEXCOORD_1"]), col=E.accessor(j, blob, at["COLOR_0"]),
                            idx=E.accessor(j, blob, p["indices"]).reshape(-1, 3)))
        cache[name] = out
    return cache[name]


# ------------------------------------------------------------------ old chunks, moved to the local origin
def cut_walls(pos, uv0, cuts, O):
    """raise the bottom of the old wall quads listed in cuts ([ae, as, be, bs, y]) to y (positions relative to O)"""
    if not cuts:
        return 0
    Q = pos.reshape(-1, 4, 3)
    U = uv0.reshape(-1, 4, 2)
    n = 0
    for ae, as_, be, bs, y in cuts:
        a = np.array([ae - O[0], as_ - O[1]]); b = np.array([be - O[0], bs - O[1]])
        lo = Q[:, :, 1].min(1) < .05
        g = Q[:, :, [0, 2]]
        da = np.linalg.norm(g - a, axis=2).min(1); db = np.linalg.norm(g - b, axis=2).min(1)
        for q in np.nonzero(lo & (da < .06) & (db < .06))[0]:
            bot = Q[q, :, 1] < .05
            Q[q, bot, 1] = y
            U[q, bot, 1] = y / 3.2
            n += 1
    return n


for c in world["chunks"]:
    if "file" not in c or not (c["east"] < area[2] + 80 and c["east"] + 400 > area[0] - 80 and c["south"] < area[3] + 80 and c["south"] + 400 > area[1] - 80):
        continue
    j, blob = E.read_glb(WL.U / c["file"])
    w = E.GLBWriter()
    prims = []
    for p in j["meshes"][0]["primitives"]:
        at = p["attributes"]
        pos = E.accessor(j, blob, at["POSITION"]).astype(np.float64) + np.array([c["east"] - O[0], 0, c["south"] - O[1]])
        keep = (np.abs(pos[:, 0]) < (area[2] - area[0]) / 2 + 80) & (np.abs(pos[:, 2]) < (area[3] - area[1]) / 2 + 80)
        I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        I = I[keep[I].all(1)]
        if not len(I):
            continue
        col = E.accessor(j, blob, at["COLOR_0"]) if "COLOR_0" in at else np.ones((len(pos), 4))
        uv0 = E.accessor(j, blob, at["TEXCOORD_0"]).copy()
        if j["materials"][p["material"]]["name"] == "facade" and not OLD:
            n_cut = cut_walls(pos, uv0, plan.get("cuts", {}).get(Path(c["file"]).stem, []), O)
        prims.append(dict(pos=pos, nrm=E.accessor(j, blob, at["NORMAL"]), uv0=uv0, col=col, idx=I,
                          material=(j["materials"][p["material"]]["name"], {})))
    if prims:
        w.mesh(Path(c["file"]).stem, prims)
        w.write(OUT / f"OLD_{Path(c['file']).stem}.glb")

for sg in world.get("signs", []):
    if not (area[0] - 400 < sg["east"] < area[2] and area[1] - 400 < sg["south"] < area[3]):
        continue
    j, blob = E.read_glb(WL.U / sg["file"])
    pr = j["meshes"][0]["primitives"][0]; at = pr["attributes"]
    pos = E.accessor(j, blob, at["POSITION"]).astype(np.float64) + np.array([sg["east"] - O[0], 0, sg["south"] - O[1]])
    I = E.accessor(j, blob, pr["indices"]).reshape(-1, 3)
    keep = (np.abs(pos[:, 0]) < (area[2] - area[0]) / 2 + 60) & (np.abs(pos[:, 2]) < (area[3] - area[1]) / 2 + 60)
    I = I[keep[I].all(1)]
    if len(I):
        w = E.GLBWriter()
        w.mesh(Path(sg["file"]).stem, [dict(pos=pos, nrm=E.accessor(j, blob, at["NORMAL"]), uv0=E.accessor(j, blob, at["TEXCOORD_0"]), idx=I, material=("signs", {}))])
        w.write(OUT / f"SIGN_{Path(sg['file']).stem}.glb")

# ------------------------------------------------------------------ units, baked with their transforms
SKIN = {"skin": "plaster", "skinstone": "stone"}
acc = defaultdict(lambda: dict(pos=[], nrm=[], uv0=[], uv1=[], col=[], idx=[], n=0))
count = 0
items = [u for us in plan["chunks"].values() for u in us
         if area[0] - 2 < u[1] < area[2] + 2 and area[1] - 2 < u[2] < area[3] + 2] if not OLD else []
for name, e, s, y, th, sz, sy, tint in items:
    ne, ns = math.cos(th), -math.sin(th)              # outward (east, south)
    te, ts = -ns, ne                                    # along the wall
    tcol = (np.array([(tint >> 16 & 255) / 255, (tint >> 8 & 255) / 255, (tint & 255) / 255])) ** 2.2   # sRGB paint -> linear vertex colour
    for p in unit_prims(name):
        P = p["pos"]
        x, yy, z = P[:, 0], P[:, 1] * sy, P[:, 2] * sz
        we = e - O[0] + ne * x + te * z
        ws = s - O[1] + ns * x + ts * z
        pos = np.column_stack([we, y + yy, ws])
        N = p["nrm"]
        nrm = np.column_stack([ne * N[:, 0] + te * N[:, 2], N[:, 1], ns * N[:, 0] + ts * N[:, 2]])
        mat = SKIN.get(p["mat"], p["mat"])
        col = p["col"].copy()
        if p["mat"] in SKIN:
            col[:, :3] = tcol
        a = acc[mat]
        a["idx"].append(p["idx"] + a["n"]); a["n"] += len(P)
        a["pos"].append(pos); a["nrm"].append(nrm); a["uv0"].append(p["uv0"] * np.array([sz, sy]) if mat in ("plaster", "stone") else p["uv0"])
        a["uv1"].append(p["uv1"]); a["col"].append(col)
    count += 1
if acc:
    w = E.GLBWriter()
    w.mesh("CITY_units", [dict(pos=np.concatenate(a["pos"]), nrm=np.concatenate(a["nrm"]), uv0=np.concatenate(a["uv0"]),
                               uv1=np.concatenate(a["uv1"]), col=np.concatenate(a["col"]), idx=np.concatenate(a["idx"]),
                               material=(m, {"doubleSided": m in ("fabric", "glass")})) for m, a in acc.items()])
    w.write(OUT / "CITY_units.glb")
tris = sum(len(np.concatenate(a["idx"])) for a in acc.values()) if acc else 0
print(f"{count:,} units, {tris:,} triangles -> {OUT}")

# ------------------------------------------------------------------ cameras: street spots with a free view
import shapely
from shapely.geometry import LineString, Point
names = {Path(c["file"]).stem for c in world["chunks"] if "file" in c and c["east"] < area[2] + 80 and c["east"] + 400 > area[0] - 80
         and c["south"] < area[3] + 80 and c["south"] + 400 > area[1] - 80}
B = WL.load(world, names)
foot = shapely.STRtree([b.poly for b in B.values()])
polys = [b.poly for b in B.values()]
rtree, rtris = WL.road_geoms(world, names)
road = shapely.unary_union(rtris).buffer(.05)
def free(p, q=None):
    """a camera spot on the road, 1.5 m clear of buildings (q: the line of sight must not cross a building)"""
    if q is None:
        return road.contains(Point(*p)) and not any(polys[i].distance(Point(*p)) < 1.5 for i in foot.query(Point(*p).buffer(1.6)))
    g = LineString([tuple(p), tuple(q)])
    return not any(polys[i].intersects(g) for i in foot.query(g))
units = defaultdict(list)
for u in [u for us in plan["chunks"].values() for u in us if area[0] + 25 < u[1] < area[2] - 25 and area[1] + 25 < u[2] < area[3] - 25]:
    units[(round(u[4], 1), round(u[1] * math.cos(u[4]) - u[2] * math.sin(u[4]), 0))].append(u)   # same wall line
def cam_for(kind, h, look_up, lens, along=False, avoid=()):
    """the wall run with most units of `kind` that has a clear spot 6-14 m in front of it"""
    best = None
    for us in units.values():
        k = sum(1 for u in us if kind in u[0])
        if k < 3:
            continue
        mid = np.mean([[u[1], u[2]] for u in us], 0)
        if any(np.hypot(*(mid - a)) < 25 for a in avoid):
            continue
        th = us[0][4]
        n = np.array([math.cos(th), -math.sin(th)]); t = np.array([-n[1], n[0]])
        d = next((d for d in (14, 12, 10, 8, 6, 5, 4) if free(mid + n * d) and free(mid + n * .8, mid + n * d)), None)
        if d is None:
            continue
        for side in (-9, -6, -3, 0, 3, 6, 9):
            p = mid + n * d * .8 + t * side
            if free(p) and free(p, mid + n * .5):
                sc = k + d * .5 - abs(side) * .1
                if best is None or sc > best[0]:
                    best = (sc, mid, n, t, p, d)
                break
    if best is None:
        return None
    _, mid, n, t, p, d = best
    tgt = mid + n * d * .5 + t * 40 if along else mid - t * (p - mid) @ t * .3
    return dict(pos=[*p, h], target=[*tgt, look_up], lens=lens), mid
cams = []
for nm, kind, h, up, lens, along in (("shops", "shop", 1.7, 3.2, 22, False), ("street", "shop", 1.7, 4.5, 20, True),
                                      ("facade", "bal", 2.0, 8.0, 18, False), ("upper", "win", 1.7, 9.0, 22, False)):
    r = cam_for(kind, h, up, lens, along, [c["_mid"] for c in cams if c["name"] != "shops" or nm != "street"])
    if r:
        cams.append(dict(name=nm, _mid=r[1].tolist(), **r[0]))
cams.append(dict(name="aerial", pos=[O[0] - 70, O[1] + 90, 55], target=[O[0], O[1], 8], lens=30))
for c in cams:
    c.pop("_mid", None)
(OUT / "layout.json").write_text(json.dumps(dict(origin=list(O), line=[list(O), [O[0], O[1] - 1]], cams=cams), indent=1))
print("cams", [c["name"] for c in cams])
