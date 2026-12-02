"""Check that remark.py changed nothing but the road paint: compares every rewritten GLB with its copy in a backup
folder, material by material (triangle count, and for everything except 'marking' the exact vertex positions).
  tools/.venv/bin/python tools/map/remark_check.py <backup root containing build/...>"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as E  # noqa: E402

B = Path(sys.argv[1])
groups = {"base chunks": "build/unreal/chunks", "city cut copies": "build/city/chunks",
          "burns road strips": "build/hero/burns_road/strip", "tower strips": "build/hero/towers/strip"}


def prims(path):
    j, blob = E.read_glb(path)
    out = {}
    for p in j["meshes"][0]["primitives"]:
        m = j["materials"][p["material"]]["name"]
        P = E.accessor(j, blob, p["attributes"]["POSITION"])
        I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        out[m] = (len(I), P[I])
    return out


bad_total = 0
for label, rel in groups.items():
    files = sorted((ROOT / rel).glob("*.glb"))
    same = changed = bad = 0
    paint = [0, 0]
    for f in files:
        old_f = B / rel / f.name
        if not old_f.exists():
            print(f"  {label}: {f.name} has no backup copy")
            bad += 1
            continue
        a, b = prims(old_f), prims(f)
        if set(a) - {"marking"} != set(b) - {"marking"}:
            print(f"  {label}: {f.name} materials {sorted(a)} -> {sorted(b)}")
            bad += 1
            continue
        ok = True
        for m in a:
            if m == "marking":
                continue
            if a[m][0] != b[m][0] or not np.array_equal(a[m][1], b[m][1]):
                print(f"  {label}: {f.name} '{m}' changed ({a[m][0]} -> {b[m][0]} triangles)")
                ok = False
        if not ok:
            bad += 1
            continue
        ta, tb = a.get("marking", (0,))[0], b.get("marking", (0,))[0]
        paint[0] += ta; paint[1] += tb
        changed += ta != tb
        same += ta == tb
    bad_total += bad
    print(f"{label}: {len(files)} files, paint changed in {changed}, unchanged {same}, PROBLEMS {bad}; paint triangles {paint[0]:,} -> {paint[1]:,}")
print("CHECK", "PASSED" if bad_total == 0 else f"FAILED ({bad_total})")
