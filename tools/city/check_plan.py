"""Offline placement check of build/city/plan.json against the old walls (no Unreal needed):
every facade unit must stand on a wall of a building (centre on the wall line, within 2 cm), face out of that building,
and the units of one wall storey must tile it without gaps or overlaps.
  tools/.venv/bin/python tools/city/check_plan.py"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "city"), str(ROOT / "tools" / "unreal")]
import modules as M  # noqa: E402
import walls as WL  # noqa: E402

plan = json.loads((ROOT / "build" / "city" / "plan.json").read_text())
world = json.loads((WL.U / "world.json").read_text())
names = set(plan["chunks"])
B = WL.load(world, names)
W = [w for b in B.values() for w in b.walls]
segs = [LineString([tuple(w.a), tuple(w.b)]) for w in W]
tree = shapely.STRtree(segs)
units = [u for us in plan["chunks"].values() for u in us]
bad_off, bad_dir, worst = 0, 0, 0.0
on_wall = defaultdict(list)
P = shapely.points([(u[1], u[2]) for u in units])
pairs = tree.query(P, predicate="dwithin", distance=0.02)          # every wall within 2 cm of each unit
cand = defaultdict(list)
for k, i in zip(*pairs):
    cand[k].append(i)
WN = np.array([w.n for w in W])
TH = np.array([u[4] for u in units])
for k, u in enumerate(units):
    name, e, s, y, th, sz, sy, tint = u
    cs = cand.get(k)
    if not cs:
        bad_off += 1
        continue
    n = np.array([math.cos(th), -math.sin(th)])
    if "corner" in name:
        continue
    best = max(cs, key=lambda i: WN[i] @ n)                        # the wall this unit faces out of
    if WN[best] @ n < .999:
        bad_dir += 1
        continue
    w = W[best]
    if "cap" not in name:
        on_wall[(best, round(y, 2))].append((float(np.dot(np.array([e, s]) - w.a, (w.b - w.a) / w.L)), sz * M.W))
worst = float(max(segs[i].distance(P[k]) for k, i in zip(*pairs))) if len(pairs[0]) else 0.0
gaps = overl = 0
gap_walls = []
for (i, y), xs in on_wall.items():
    xs.sort()
    L = W[i].L
    ends = [(c - wd / 2, c + wd / 2) for c, wd in xs]
    if abs(ends[0][0]) > .02 or abs(ends[-1][1] - L) > .02:
        gaps += 1
        gap_walls.append((i, y, round(ends[0][0], 2), round(L - ends[-1][1], 2), len(xs), round(L, 2), W[i].bays))
    for (a0, a1), (b0, b1) in zip(ends, ends[1:]):
        if b0 - a1 > .02:
            gaps += 1
        elif a1 - b0 > .02:
            overl += 1
print(f"{len(units):,} units checked")
print(f"  off their wall (> 2 cm): {bad_off:,}   worst distance {worst * 100:.2f} cm")
print(f"  facing the wrong way:    {bad_dir:,}")
print(f"  wall storeys {len(on_wall):,}: with gaps {gaps:,}, with overlaps {overl:,}")
print("  sample gaps (wall, y, start gap, end gap, units, length, bays):", gap_walls[:6])
