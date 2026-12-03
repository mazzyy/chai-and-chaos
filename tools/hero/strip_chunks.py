"""Cut the generic buildings, kerbs, wires and signs out of the map chunks under a hero street.
Writes stripped copies to build/hero/<street>/strip/ (the originals stay untouched)."""
import json, sys
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as e
D = ROOT / "build" / "hero" / sys.argv[1]; U = ROOT / "build" / "unreal"; OUT = D / "strip"; OUT.mkdir(exist_ok=True)
L = json.loads((D / "layout.json").read_text()); W = json.loads((U / "world.json").read_text())
clear = unary_union([Polygon(p) for p in L["clear"]]).buffer(1.3); corr = Polygon(L["corridor"]) if L["corridor"] else Polygon()
# whole original outlines: both triangles of every wall quad lie on them (cutting by corridor left half walls = slanted wedges)
orig = unary_union([Polygon(p).buffer(0) for p in L["originals"]]).buffer(.4)
# hero flyovers: the map's own raised decks / sunken trenches inside these outlines go (anything off the ground)
raised = unary_union([Polygon(p).buffer(0) for p in L.get("raised", [])]) if L.get("raised") else Polygon()
high = unary_union([Polygon(p).buffer(0) for p in L.get("raised_high", [])]) if L.get("raised_high") else Polygon()   # wide old pillars: only what stands > 1 m
# sea fix (layout "sea": true): buildings standing on the sea go whole, roads / pavements on it are cut;
# chunks already cut by other saved hero work are skipped (their cut would be undone)
SEA = None
if L.get("sea"):
    SEA = shapely.from_wkb((ROOT / "build/hero/sea_water.wkb").read_bytes())
    shapely.prepare(SEA)
    taken = set()
    for f in (ROOT / "build/hero").glob("*/strip/strip.json"):
        if f.parent.parent.name != sys.argv[1]:
            taken |= {s_["name"] for s_ in json.loads(f.read_text())}
sea_outlines = []


done = []
for kind, items in (("chunks", W["chunks"]), ("signs", W["signs"])):
    for c in items:
        if "file" not in c: continue
        b = shapely.box(c["east"] - 5, c["south"] - 5, c["east"] + 405, c["south"] + 405)
        sea_here = SEA is not None and kind == "chunks" and Path(c["file"]).stem not in taken and b.intersects(SEA)
        if not b.intersects(corr.union(clear).union(raised)) and not sea_here: continue
        j, blob = e.read_glb(U / c["file"]); w = e.GLBWriter(); prims = []; cut = 0
        for p in j["meshes"][0]["primitives"]:
            at = p["attributes"]; mat = j["materials"][p["material"]]; name = mat["name"]
            g = {k: e.accessor(j, blob, at[k]) if k in at else None for k in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0")}
            I = e.accessor(j, blob, p["indices"]).reshape(-1, 3).astype(np.int64); P = g["POSITION"]
            t = P[I].mean(1); x, y, z = t[:, 0] + c["east"], t[:, 1], t[:, 2] + c["south"]
            kill = np.zeros(len(I), bool)
            incl, inco = shapely.contains_xy(clear, x, z), shapely.contains_xy(corr, x, z)
            if kind == "signs": kill = incl | (inco & (y > .4))
            elif name in ("facade", "roof", "trim", "metal", "prop"):
                kill = shapely.contains_xy(orig, x, z)
                # a wall is two triangles with the same pair of ground points: if one goes, both go
                q = np.round(P[I][:, :, [0, 2]], 2); key = [tuple(sorted({tuple(v) for v in t_})) for t_ in q]
                dead = {k for k, d_ in zip(key, kill) if d_}; kill = np.array([k in dead for k in key]) if name == "facade" and len(key) else kill
            elif name in ("wire",): kill = inco | incl
            elif name in ("concrete", "marking", "lamp"): kill = inco | (incl & (y > .28))
            if not raised.is_empty and kind == "chunks" and name in ("asphalt", "concrete", "marking", "lamp"):
                kill |= shapely.contains_xy(raised, x, z) & (np.abs(y) > .3)
                if name in ("asphalt", "concrete") and not high.is_empty:
                    kill |= shapely.contains_xy(high, x, z) & (y > 1.0)
            if sea_here and name in ("asphalt", "concrete", "marking", "paving", "grass", "sand", "dirt", "gravel", "lamp", "wire"):
                kill |= shapely.contains_xy(SEA, x, z)          # buildings on the water are cut via "originals" (sea_fix.py)
            cut += int(kill.sum()); I = I[~kill]
            if not len(I): continue
            used, inv = np.unique(I.ravel(), return_inverse=True)
            s = lambda a: None if a is None else a[used]
            prims.append(dict(pos=s(P), nrm=s(g["NORMAL"]), uv0=s(g["TEXCOORD_0"]), uv1=s(g["TEXCOORD_1"]), col=s(g["COLOR_0"]), idx=inv.reshape(-1, 3), material=(name, {})))
        if cut and not prims:                                 # nothing left (a chunk that only held an old flyover): hide it instead
            nm = Path(c["file"]).stem; done.append(dict(kind=kind, name=nm, empty=True)); print(kind, nm, "cut", cut, "-> empty, hide")
        elif cut:
            nm = Path(c["file"]).stem; w.mesh(nm + "_" + sys.argv[1], prims); w.write(OUT / f"{nm}_{sys.argv[1]}.glb"); done.append(dict(kind=kind, name=nm)); print(kind, nm, "cut", cut)
(OUT / "strip.json").write_text(json.dumps(done))
if SEA is not None:
    print("sea fix: roads / pavements on the water cut in", sum(1 for d_ in done), "chunks")
