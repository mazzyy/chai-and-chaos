"""After tools/city/house_place.py: what Unreal needs for the houses (originals are never changed).
  build/city/houses/chunks/<chunk>_house.glb   the chunk mesh the level shows now (the shop-cut city copy if there is one,
                                               else the map chunk) minus the walls / roofs of the replaced buildings
  build/city/houses/signs/<signs>_house.glb    sign meshes minus boards on replaced buildings (only where any)
  build/city/houses/export.json                per chunk: source, triangles cut; footprints (world metres) for the
                                               Unreal clean-up (3D facade units, balconies, ACs, doors, gates, tanks, trees)
  tools/.venv/bin/python tools/city/house_export.py"""
import json
import sys
from collections import defaultdict
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
E = D.E
H = D.ROOT / "build" / "city" / "houses"
BUILDING = {"facade", "roof"}


def cut_glb(src, dst, off, zone, mats, name):
    j, blob = E.read_glb(src)
    prims, cut = [], 0
    for p in j["meshes"][0]["primitives"]:
        at = p["attributes"]
        mat = j["materials"][p["material"]]["name"]
        g = {k: E.accessor(j, blob, v) for k, v in at.items()}
        I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        if mat in mats:
            cen = g["POSITION"][I].mean(1)
            hit = shapely.contains_xy(zone, cen[:, 0] + off[0], cen[:, 2] + off[1])
            cut += int(hit.sum())
            I = I[~hit]
        if not len(I):
            continue
        prims.append(dict(pos=g["POSITION"], nrm=g.get("NORMAL"), uv0=g.get("TEXCOORD_0"), uv1=g.get("TEXCOORD_1"),
                          col=g.get("COLOR_0"), idx=I.ravel(), material=(mat, {})))
    for p in prims:                                      # GLBWriter wants every attribute present or absent consistently
        for k in ("uv1", "col"):
            if p[k] is None:
                p.pop(k)
    w = E.GLBWriter()
    w.mesh(name, prims)
    dst.parent.mkdir(parents=True, exist_ok=True)
    w.write(dst)
    return cut, sum(len(p["idx"]) // 3 for p in prims)


G = "/Game/Jinnistan"
PROP_PATH = {"P:SM_DoorWood": f"{G}/Props/SM_DoorWood/StaticMeshes/SM_DoorWood", "P:SM_DoorCarved": f"{G}/Props/SM_DoorCarved/StaticMeshes/SM_DoorCarved",
             "P:SM_DoorSteel": f"{G}/Props/SM_DoorSteel/StaticMeshes/SM_DoorSteel", "P:SM_Gate": f"{G}/Props/SM_Gate/StaticMeshes/SM_Gate",
             "P:SM_Palm": f"{G}/Hero/nature/Plants/NT_Palm/StaticMeshes/NT_Palm", "C:cl-planter": f"{G}/Hero/props/cl-planter/StaticMeshes/cl-planter"}
NATURAL_H = {"P:SM_DoorWood": 2.35, "P:SM_DoorCarved": 2.7, "P:SM_DoorSteel": 2.25}


def prop_path(asset):
    if asset in PROP_PATH:
        return PROP_PATH[asset]
    pre, n = asset[:2], asset[2:]
    return {"V:": f"{G}/Hero/vehicles/{n}/StaticMeshes/{n}", "N:": f"{G}/Hero/vegetation/{n}/StaticMeshes/{n}"}[pre]


def unreal_plan(P, world, per):
    """everything the Unreal commit does, worked out here (Unreal's Python has no shapely / numpy)"""
    import math
    sys.path.insert(0, str(D.ROOT / "tools" / "hero"))
    import props_place as PP
    lib = json.loads((H / "lib" / "lib.json").read_text())
    rng = D.rng_for("house-props")
    houses, bodies = [], []
    for mesh, e, s, y, th, sx, sz, _, _ in P["items"]:
        houses.append([mesh, e, s, th, sx, sz])
        T = np.array([math.cos(th), -math.sin(th)]); N = np.array([-T[1], T[0]])
        u0, u1, v0, v1 = lib[mesh]["foot"]
        O = np.array([e, s])
        q = [O + T * u * sx + N * v * sz for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        bodies.append(Polygon(q).buffer(.6))
    props = []
    for a in P["attach"]:
        T, N = np.array(a["T"]), np.array(a["N"])
        fwd = T if a.get("along") else -N
        asset, sc, y, axis = a["asset"], 1.0, a["y"], "x"
        if asset in NATURAL_H:
            sc = a["h"] / NATURAL_H[asset]
        elif asset == "P:SM_Gate":
            sc = min(a["w"] / 4.3, a["h"] / 2.6)
        elif asset == "P:SM_Palm":
            sc, ang = a.get("size", 6.0), rng.uniform(0, 6.283)
            fwd = np.array([math.cos(ang), math.sin(ang)])
        elif asset.startswith("N:"):
            sc, ang = a.get("size", .8), rng.uniform(0, 6.283)
            fwd = np.array([math.cos(ang), math.sin(ang)])
        elif asset.startswith("C:"):
            lo, hi = PP.box(asset[2:])
            how, size = PP.SPEC[asset[2:]]
            sc = size / ((hi[1] - lo[1]) if how == "h" else max(hi[0] - lo[0], hi[2] - lo[2]))
            y, axis = y - lo[1] * sc, "y"
        props.append([prop_path(asset), a["e"], a["s"], round(float(y), 3), round(D.th_of(fwd), 5), round(float(sc), 4), axis])
    # 3D facade units on replaced buildings (same ring test as the offline preview)
    plan = json.loads((D.ROOT / "build" / "city" / "plan.json").read_text())
    rings = [p.exterior.buffer(.7) for ps in per.values() for p in ps]
    rt = shapely.STRtree(rings)
    units = []
    for us in plan["chunks"].values():
        for name, e, s, y, th, sz, sy, tint in us:
            pt = shapely.Point(e, s)
            if any(rings[i].contains(pt) for i in rt.query(pt)):
                units.append([name, round(e * 10), round(s * 10), round(y * 10)])
    # old map details on / around replaced buildings, roof clutter on them, old trees inside the new houses
    fps = [p for ps in per.values() for p in ps]
    near = shapely.union_all([p.buffer(1.3) for p in fps])
    roof = shapely.union_all([p.buffer(.3) for p in fps])
    yard = shapely.union_all([p.buffer(2.5) for p in fps])
    body = shapely.union_all(bodies)
    det = {}
    def pick(kind, rows, zone, with_y):
        if not rows:
            return
        A = np.array([[r[0], r[1]] for r in rows])
        hit = shapely.contains_xy(zone, A[:, 0], A[:, 1])
        det[kind] = [[round(r[0] * 10), round(r[1] * 10)] + ([round(r[2] * 10)] if with_y else []) for r, h in zip(rows, hit) if h]
    for k in ("balcony", "ac", "door", "door-wood", "door-carved", "door-steel", "gate"):
        pick(k, world["props"].get(k, []), near, True)
    pick("dish-antenna", world["props"].get("dish-antenna", []), roof, False)
    pick("charpai", world["props"].get("charpai", []), yard, False)
    pick("plastic-table", world["props"].get("plastic-table", []), yard, False)
    pick("tank", world["instances"].get("tank", []), roof, False)
    for k in ("tree", "palm", "bush", "grass"):
        pick(k, world["instances"].get(k, []), body, False)
    swaps = sorted(per)
    return dict(houses=houses, props=props, units=units, details=det, swaps=swaps)


def main():
    P = json.loads((H / "place.json").read_text())
    world = json.loads((D.U / "world.json").read_text())
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    signs = {Path(s["file"]).stem: s for s in world["signs"]}
    per = defaultdict(list)
    for chunk, key, fp in P["remove"]:
        per[chunk].append(Polygon(fp).buffer(0))
    out = dict(chunks={}, signs={}, footprints=[r[2] for r in P["remove"]])
    for chunk, polys in sorted(per.items()):
        c = byname[chunk]
        zone = shapely.union_all([p.buffer(.35) for p in polys])
        city = D.ROOT / "build" / "city" / "chunks" / f"{chunk}_city.glb"
        src = city if city.exists() else D.U / c["file"]
        cut, left = cut_glb(src, H / "chunks" / f"{chunk}_house.glb", (c["east"], c["south"]), zone, BUILDING, f"{chunk}_house")
        out["chunks"][chunk] = dict(source="city" if city.exists() else "map", cut=cut, tris=left, houses=len(polys))
        sn = chunk.replace("SM_Chunk_", "SM_Signs_")
        if sn in signs:
            s = signs[sn]
            sz = shapely.union_all([p.buffer(1.2) for p in polys])
            n, left = cut_glb(D.U / s["file"], H / "signs" / f"{sn}_house.glb", (s["east"], s["south"]), sz, {"signs", "M_Signs"}, f"{sn}_house")
            if n:
                out["signs"][sn] = dict(cut=n, tris=left)
            else:
                (H / "signs" / f"{sn}_house.glb").unlink()
    out["unreal"] = unreal_plan(P, world, per)
    (H / "export.json").write_text(json.dumps(out, separators=(",", ":")))
    u = out["unreal"]
    print(f"[house-export] Unreal: {len(u['houses']):,} houses, {len(u['props']):,} props, {len(u['units']):,} facade units and "
          f"{sum(len(v) for v in u['details'].values()):,} old details / trees to remove: { {k: len(v) for k, v in u['details'].items()} }")
    tc = sum(v["cut"] for v in out["chunks"].values())
    print(f"[house-export] {len(out['chunks'])} chunk copies ({sum(v['source'] == 'city' for v in out['chunks'].values())} from shop-cut copies), "
          f"{tc:,} building triangles cut; {len(out['signs'])} sign copies, {sum(v['cut'] for v in out['signs'].values())} board triangles cut")


if __name__ == "__main__":
    main()
