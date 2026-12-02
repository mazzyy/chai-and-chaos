"""List the chunk meshes whose road paint changed (compared with a backup) for tools/unreal/remark_import.py.
  tools/.venv/bin/python tools/map/remark_list.py <backup root>   -> build/map/remark_import.json"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as E  # noqa: E402

B = Path(sys.argv[1])
G = "/Game/Jinnistan"


def paint_and_tris(path):
    j, blob = E.read_glb(path)
    paint, tris = None, 0
    for p in j["meshes"][0]["primitives"]:
        I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        tris += len(I)
        if j["materials"][p["material"]]["name"] == "marking":
            paint = E.accessor(j, blob, p["attributes"]["POSITION"])[I]
    return paint, tris


out = []
for rel, folder, asset in (("build/unreal/chunks", lambda s: f"{G}/World/Chunks", lambda s: f"{G}/World/Chunks/{s}/StaticMeshes/{s}"),
                           ("build/city/chunks", lambda s: f"{G}/City/Chunks/{s}", lambda s: f"{G}/City/Chunks/{s}/{s}/StaticMeshes/{s}"),
                           ("build/hero/burns_road/strip", lambda s: f"{G}/Hero/burns_road/Strip", lambda s: f"{G}/Hero/burns_road/Strip/{s}/StaticMeshes/{s}"),
                           ("build/hero/towers/strip", lambda s: f"{G}/Hero/towers/Strip", lambda s: f"{G}/Hero/towers/Strip/{s}/StaticMeshes/{s}")):
    for f in sorted((ROOT / rel).glob("*.glb")):
        a, _ = paint_and_tris(B / rel / f.name)
        b, tris = paint_and_tris(f)
        if (a is None) != (b is None) or (a is not None and (a.shape != b.shape or not np.array_equal(a, b))):
            out.append(dict(glb=f"{rel}/{f.name}", folder=folder(f.stem), asset=asset(f.stem), tris=tris))
(ROOT / "build" / "map" / "remark_import.json").write_text(json.dumps(out, indent=0))
print(len(out), "meshes to re-import:", {r: sum(1 for o in out if o["glb"].startswith(r)) for r in ("build/unreal", "build/city", "build/hero/burns_road", "build/hero/towers")})
