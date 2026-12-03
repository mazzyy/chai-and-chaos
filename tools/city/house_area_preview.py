"""Offline check of the house placement (build/city/houses/place[_part].json) on one spot: bakes the map chunks WITHOUT the
buildings the houses replace (walls / roofs cut by footprint), the 3D facade units minus those on replaced buildings,
the placed houses and their props; writes layout.json with cameras for tools/hero/preview.py.
  tools/.venv/bin/python tools/city/house_area_preview.py <name> <east> <south> [--half 70] [--old] [--cam name:e,s,h:te,ts,th[:lens]]"""
import argparse
import json
import math
import shutil
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Point, Polygon
import dress_common as D
import dress_preview as DV
import house_preview as HPV
HOUSES = D.ROOT / "build" / "city" / "houses"
BUILDING_MATS = {"facade", "roof", "trim"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("east", type=float); ap.add_argument("south", type=float)
    ap.add_argument("--half", type=float, default=70); ap.add_argument("--old", action="store_true"); ap.add_argument("--cam", action="append", default=[])
    ap.add_argument("--plan", default="")
    a = ap.parse_args()
    O, H = (a.east, a.south), a.half
    area = (O[0] - H, O[1] - H, O[0] + H, O[1] + H)
    out = HOUSES / "area" / (a.name + ("_old" if a.old else ""))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    pf = Path(a.plan) if a.plan else (HOUSES / "place_part.json" if (HOUSES / "place_part.json").exists() else HOUSES / "place.json")
    P = json.loads(pf.read_text())
    world = json.loads((D.U / "world.json").read_text())
    plan = json.loads((D.ROOT / "build" / "city" / "plan.json").read_text())
    inside = lambda e, s, pad=0: area[0] - pad < e < area[2] + pad and area[1] - pad < s < area[3] + pad
    rem = [Polygon(r[2]) for r in P["remove"]] if not a.old else []
    rem = [p for p in rem if inside(*p.centroid.coords[0], 30)]
    cut = shapely.union_all([p.buffer(.35) for p in rem]) if rem else Polygon()
    ring = shapely.union_all([p.exterior.buffer(.7) for p in rem]) if rem else Polygon()
    # map chunks, replaced buildings cut out
    b = DV.Bake()
    n_cut = 0
    for c in world["chunks"]:
        if "file" not in c or not (c["east"] < area[2] + 60 and c["east"] + 400 > area[0] - 60 and c["south"] < area[3] + 60 and c["south"] + 400 > area[1] - 60):
            continue
        for p in DV.prims_of(D.U / c["file"]):
            pos = p["pos"] + [c["east"] - O[0], 0, c["south"] - O[1]]
            I = p["idx"][((np.abs(pos[:, 0]) < H + 60) & (np.abs(pos[:, 2]) < H + 60))[p["idx"]].any(1)]
            if p["mat"] in BUILDING_MATS and not cut.is_empty and len(I):
                cen = pos[I].mean(1)
                hit = shapely.contains_xy(cut, cen[:, 0] + O[0], cen[:, 2] + O[1])
                n_cut += int(hit.sum())
                I = I[~hit]
            if len(I):
                b.add(p["mat"], pos, p["nrm"], p["uv0"], p["col"], I)
    n_map = b.write("MAP", out / "MAP.glb")
    # facade units, minus those standing on a replaced building
    b = DV.Bake()
    n_drop = 0
    for us in plan["chunks"].values():
        for name, e, s, y, th, sz, sy, tint in us:
            if not inside(e, s, 2):
                continue
            if not ring.is_empty and ring.contains(Point(e, s)):
                n_drop += 1
                continue
            DV.place(b, DV.prims_of(DV.UNITS / f"{name}.glb"), e, s, y, th, 1.0, sz, sy, O, tint)
    n_units = b.write("UNITS", out / "UNITS.glb")
    # houses
    b = DV.Bake()
    n_h = 0
    inst = []
    if not a.old:
        for mesh, e, s, y, th, sx, sz, _, _ in P["items"]:
            if inside(e, s, 25):
                DV.place(b, DV.prims_of(HOUSES / "lib" / f"{mesh}.glb"), e, s, y, th, sx, sz, 1.0, O)
                n_h += 1
        for at in P["attach"]:
            if not inside(at["e"], at["s"], 5):
                continue
            T, N = np.array(at["T"]), np.array(at["N"])
            inst += HPV.instances_for([dict(at, u=0.0, v=0.0)], (at["e"], at["s"]), T, N)
    n_hs = b.write("HOUSES", out / "HOUSES.glb")
    cams = []
    for cs in a.cam:
        q = cs.split(":")
        cams.append(dict(name=q[0], pos=[float(x) for x in q[1].split(",")], target=[float(x) for x in q[2].split(",")], lens=float(q[3]) if len(q) > 3 else 24))
    if not cams:
        cams = [dict(name="aerial", pos=[O[0] - 55, O[1] + 65, 45], target=[O[0], O[1], 2], lens=26)]
    (out / "layout.json").write_text(json.dumps(dict(origin=list(O), line=[list(O), [O[0] + 1, O[1]]], cams=cams, instances=inst, preview_ground=True), indent=1))
    print(f"[house-area] {out.name}: map {n_map:,} tris ({n_cut:,} building tris cut), units {n_units:,} ({n_drop:,} dropped), "
          f"{n_h} houses {n_hs:,} tris, {len(inst)} props")


if __name__ == "__main__":
    main()
