"""After tools/city/plan.py: everything Unreal needs, written next to the plan (originals are never changed).
  build/city/chunks/<chunk>_city.glb   copies of the map chunks with the old wall cut away behind shops and sign bands
  build/city/kill.json                 old balcony / AC / door / gate instances that sit on a wall that gets new facades
  tools/.venv/bin/python tools/city/export.py"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "city"), str(ROOT / "tools" / "unreal")]
import export_for_unreal as E  # noqa: E402

U = ROOT / "build" / "unreal"
OUT = ROOT / "build" / "city"
KILL_KINDS = ("balcony", "ac", "door", "door-wood", "door-carved", "door-steel", "gate")


def cut_chunk(c, cuts):
    """copy of a chunk GLB with the bottom of the listed facade quads raised (positions chunk-local, cuts world)"""
    j, blob = E.read_glb(U / c["file"])
    w = E.GLBWriter()
    prims, n = [], 0
    for p in j["meshes"][0]["primitives"]:
        at = p["attributes"]
        name = j["materials"][p["material"]]["name"]
        g = {k: (E.accessor(j, blob, at[k]).copy() if k in at else None) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0")}
        idx = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        if name == "facade":
            Q = g["POSITION"].reshape(-1, 4, 3)
            UV = g["TEXCOORD_0"].reshape(-1, 4, 2)
            gr = Q[:, :, [0, 2]].astype(np.float64) + np.array([c["east"], c["south"]])
            lo = Q[:, :, 1].min(1) < .05
            for ae, as_, be, bs, y in cuts:
                da = np.linalg.norm(gr - np.array([ae, as_]), axis=2).min(1)
                db = np.linalg.norm(gr - np.array([be, bs]), axis=2).min(1)
                for q in np.nonzero(lo & (da < .06) & (db < .06))[0]:
                    bot = Q[q, :, 1] < .05
                    if Q[q, :, 1].max() <= y + .05:              # whole wall lower than the cut: leave it (never invert a quad)
                        continue
                    Q[q, bot, 1] = y
                    UV[q, bot, 1] = y / 3.2                       # facade atlas: v = height / storey
                    n += 1
        prims.append(dict(pos=g["POSITION"], nrm=g["NORMAL"], uv0=g["TEXCOORD_0"], uv1=g["TEXCOORD_1"], col=g["COLOR_0"], idx=idx, material=(name, {})))
    stem = Path(c["file"]).stem
    w.mesh(stem + "_city", prims)
    w.write(OUT / "chunks" / f"{stem}_city.glb")
    return n


def main():
    plan = json.loads((OUT / "plan.json").read_text())
    world = json.loads((U / "world.json").read_text())
    (OUT / "chunks").mkdir(parents=True, exist_ok=True)
    for f in (OUT / "chunks").glob("*.glb"):
        f.unlink()
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    total, want = 0, 0
    for ch, cuts in plan["cuts"].items():
        if cuts:
            k = cut_chunk(byname[ch], cuts)
            total += k
            want += len(cuts)
    print(f"cut chunks: {len(plan['cuts'])}, {total:,} wall quads cut for {want:,} shop walls")
    # old details on walls that now have 3D facades
    rings = [LineString(r) for rs in plan["buildings"].values() for r in rs if len(r) >= 3]
    tree = shapely.STRtree(rings)
    kill, kept = {}, {}
    for kind in KILL_KINDS:
        items = world["props"].get(kind, [])
        if not items:
            continue
        pts = shapely.points([(e, s) for e, s, *_ in items])
        hit = tree.query(pts, predicate="dwithin", distance=1.3)
        on = np.zeros(len(items), bool)
        on[np.unique(hit[0])] = True
        kill[kind] = [[round(items[i][0], 2), round(items[i][1], 2), round(items[i][2], 2)] for i in np.nonzero(on)[0]]
        kept[kind] = int((~on).sum())
    (OUT / "kill.json").write_text(json.dumps(kill, separators=(",", ":")))
    print("old details to remove:", {k: len(v) for k, v in kill.items()}, "kept:", kept)


if __name__ == "__main__":
    main()
