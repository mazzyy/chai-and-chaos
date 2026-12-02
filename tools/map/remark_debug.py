"""Debug helper: which roads lie under a spot of one chunk and what edge paint they get.
  tools/.venv/bin/python tools/map/remark_debug.py <chunk> <dx> <dy>   (metres from the chunk's south-west corner)"""
import sys
from pathlib import Path

import shapely
from shapely.geometry import Point, box

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "map"))
import build as BLD  # noqa: E402
import markings as MK  # noqa: E402
import remark as RM  # noqa: E402

name, dx, dy = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
X = RM.Ctx({name})
c = [c for c in X.chunks if Path(c["file"]).stem == name][0]
cb = box(*X.grid.chunk_box_en(c["x"], c["z"]))
p = Point(cb.bounds[0] + dx, cb.bounds[1] + dy)
near = [X.roads[i] for i in X.rtree.query(p.buffer(40))]
for ln, hw, w, ow in near:
    print(f"{hw:14s} w={w:5.1f} oneway={ow!s:5s} dist={ln.distance(p):6.1f} len={ln.length:6.0f}")
own = X.car[(c["x"], c["z"])]
big = shapely.union_all([X.car[k] for k in ((c["x"] + i, c["z"] + q) for i in (-1, 0, 1) for q in (-1, 0, 1)) if X.car.get(k) is not None])
allnear = [X.roads[i] for i in X.rtree.query(cb.buffer(40))]
e = MK.edge_lines(allnear, cb.buffer(8), big, BLD.MAIN)
print("edge strip area near the spot:", round(e.intersection(p.buffer(40)).area, 2) if e is not None else None)
print("tarmac near spot:", round(own.intersection(p.buffer(40)).area, 1))
js = [(q, r) for q, r in MK.junctions(X.roads, BLD.FOOT) if q.distance(p) < 80]
print("junction holes within 80 m:", [(round(q.distance(p), 1), round(r, 1)) for q, r in js])
mk = MK.paint(allnear, cb, own, big, BLD.MAIN, BLD.FOOT)
print("final paint near spot:", round(mk.intersection(p.buffer(40)).area, 2) if mk is not None else None)
