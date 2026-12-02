"""Redraw the white road paint in the Unreal chunk meshes (build/unreal/chunks) with the rules of tools/map/markings.py.
Only the road paint is replaced (flat 'marking' triangles at 9.5 cm); runway, taxiway and flyover paint stay.
The road tarmac is read back from the chunks themselves (9 cm main, 8.5 cm minor roads), so the new paint lies exactly
on the existing roads. Run it again after tools/unreal/reconvert_colors.py (that copies the old paint back).
  tools/.venv/bin/python tools/map/remark.py [--only SM_Chunk_m502_1420,...] [--dry]
  -> build/unreal/chunks/<chunk>.glb rewritten, build/map/remark.json (what changed)"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal")]
import build as BLD  # noqa: E402
import common as C  # noqa: E402
import export_for_unreal as E  # noqa: E402
import markings as MK  # noqa: E402
from meshkit import MeshBuilder  # noqa: E402

U = ROOT / "build" / "unreal"
OUT = ROOT / "build" / "map"
LEVELS = ((0.0895, 0.0905), (0.0845, 0.0855))   # tarmac: main roads at 9 cm, minor roads at 8.5 cm
PAINT_Y = (0.0945, 0.0955)                       # road paint at 9.5 cm


class Ctx:
    """roads (east / north) and the tarmac of every chunk, loaded once"""

    def __init__(self, names=None, pad=1):
        t0 = time.time()
        self.cfg = C.load_config()
        self.grid = C.Grid(self.cfg)
        self.cs = self.grid.chunk
        self.world = json.loads((U / "world.json").read_text())
        self.chunks = [c for c in self.world["chunks"] if "file" in c]
        roads, seen = [], set()
        for prov, city, reg in C.iter_regions(self.cfg):
            if reg.get("status") == "build" and reg.get("detail", "full") == "full":
                for r in BLD.load_region(C.OSM_DIR / f"{reg['id']}.json", self.grid, roads_only=False)["roads"].values():
                    k = (r[0].wkb, r[1])
                    if k not in seen:
                        seen.add(k)
                        roads.append(r)
        self.roads = roads
        self.rtree = shapely.STRtree([r[0] for r in roads])
        want = None
        if names:
            ks = {(c["x"], c["z"]) for c in self.chunks if Path(c["file"]).stem in names}
            want = {(x + i, z + k) for x, z in ks for i in range(-pad, pad + 1) for k in range(-pad, pad + 1)}
        self.car, self.glb = {}, {}
        for c in self.chunks:
            if want is not None and (c["x"], c["z"]) not in want:
                continue
            j, blob = E.read_glb(U / c["file"])
            self.glb[c["file"]] = (j, blob)
            levels = []
            for lo, hi in LEVELS:
                polys = []
                for p in j["meshes"][0]["primitives"]:
                    if j["materials"][p["material"]]["name"] != "asphalt":
                        continue
                    P = E.accessor(j, blob, p["attributes"]["POSITION"]).astype(np.float64)
                    I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
                    g, _ = self.tri_polys(P, I, c["x"], c["z"], lo, hi)
                    polys.extend(g)
                if polys:
                    levels.append(shapely.union_all(polys, grid_size=0.001))
            self.car[(c["x"], c["z"])] = shapely.union_all(levels, grid_size=0.001) if levels else None
        print(f"[remark] {len(roads):,} roads, tarmac of {len(self.car)} chunks in {time.time() - t0:.0f}s")

    def tri_polys(self, P, I, cx, cz, ylo, yhi, nrm=None):
        """triangles (chunk-local glTF) with all three corners at ylo..yhi, as polygons in east / north"""
        T = P[I]
        ok = (T[:, :, 1] >= ylo).all(1) & (T[:, :, 1] <= yhi).all(1)
        if nrm is not None:
            ok &= (np.asarray(nrm)[I][:, :, 1] > .99).all(1)
        T = T[ok]
        en = np.stack([T[:, :, 0] + cx * self.cs, -cz * self.cs - T[:, :, 2]], 2)
        return shapely.polygons(en), ok

    def paint(self, c):
        """new road paint polygon of chunk c (east / north), and the polygons of its old road paint"""
        cx, cz = c["x"], c["z"]
        cbox = box(*self.grid.chunk_box_en(cx, cz))
        own = self.car.get((cx, cz))
        big = [self.car[k] for k in ((cx + i, cz + q) for i in (-1, 0, 1) for q in (-1, 0, 1)) if self.car.get(k) is not None]
        car_big = shapely.union_all(big).intersection(cbox.buffer(60)) if big else None
        near = [self.roads[i] for i in self.rtree.query(cbox.buffer(40))]
        mk = MK.paint(near, cbox, own, car_big, BLD.MAIN, BLD.FOOT) if own is not None else None
        j, blob = self.glb[c["file"]]
        old = []
        for p in j["meshes"][0]["primitives"]:
            if j["materials"][p["material"]]["name"] == "marking":
                at = p["attributes"]
                g, _ = self.tri_polys(E.accessor(j, blob, at["POSITION"]).astype(np.float64), E.accessor(j, blob, p["indices"]).reshape(-1, 3),
                                      cx, cz, *PAINT_Y, nrm=E.accessor(j, blob, at["NORMAL"]))
                old.extend(g)
        return mk, old

    def rewrite(self, c, mk):
        """chunk GLB prims with the road paint replaced by mk"""
        cx, cz = c["x"], c["z"]
        j, blob = self.glb[c["file"]]
        new = None
        if mk is not None and not mk.is_empty:
            mb = MeshBuilder(self.grid.chunk_box_en(cx, cz)[0::3])          # origin (east0, north1) like build.py
            mb.flat(mk, 0.095, BLD.T["marking"], "marking", uv_scale=0.5)
            if "marking" in mb.prims and mb.prims["marking"].n:
                pos, nrm, uv, cc, ii, _ = mb.prims["marking"].arrays()
                new = dict(pos=pos, nrm=nrm, uv0=uv, col=cc.astype(np.float32) / 255.0, idx=ii.reshape(-1, 3))
        prims, had = [], False
        for p in j["meshes"][0]["primitives"]:
            at = p["attributes"]
            mat = j["materials"][p["material"]]["name"]
            g = {k: (E.accessor(j, blob, at[k]) if k in at else None) for k in ("POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "COLOR_0")}
            idx = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
            if mat != "marking":
                prims.append(dict(pos=g["POSITION"], nrm=g["NORMAL"], uv0=g["TEXCOORD_0"], uv1=g["TEXCOORD_1"], col=g["COLOR_0"], idx=idx, material=(mat, {})))
                continue
            had = True
            _, road = self.tri_polys(g["POSITION"].astype(np.float64), idx, cx, cz, *PAINT_Y, nrm=g["NORMAL"])
            parts = [dict(pos=g["POSITION"], nrm=g["NORMAL"], uv0=g["TEXCOORD_0"], col=g["COLOR_0"], idx=idx[~road])]   # runway / flyover paint
            if new is not None:
                parts.append(new)
            m = merge(parts)
            if m is not None:
                prims.append(dict(**m, material=("marking", {})))
        if not had and new is not None:
            prims.append(dict(**merge([new]), material=("marking", {})))
        return prims, had


def merge(parts):
    P_, N_, UV_, C_, I_, base = [], [], [], [], [], 0
    for q in parts:
        if not len(q["idx"]):
            continue
        used, inv = np.unique(np.asarray(q["idx"]).ravel(), return_inverse=True)
        P_.append(np.asarray(q["pos"], np.float32)[used]); N_.append(np.asarray(q["nrm"], np.float32)[used])
        UV_.append(np.asarray(q["uv0"], np.float32)[used]); C_.append(np.asarray(q["col"], np.float32)[used])
        I_.append(inv.reshape(-1, 3) + base)
        base += len(used)
    if not I_:
        return None
    return dict(pos=np.concatenate(P_), nrm=np.concatenate(N_), uv0=np.concatenate(UV_), col=np.concatenate(C_), idx=np.concatenate(I_))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    only = set(a.only.split(",")) if a.only else None
    X = Ctx(only)
    report = []
    for c in X.chunks:
        name = Path(c["file"]).stem
        if (only and name not in only) or c["file"] not in X.glb:
            continue
        mk, old = X.paint(c)
        old_a = float(shapely.area(np.array(old, dtype=object)).sum()) if old else 0.0
        new_a = float(mk.area) if mk is not None else 0.0
        if not old and new_a == 0:
            continue
        prims, had = X.rewrite(c, mk)
        report.append(dict(chunk=name, old_m2=round(old_a, 1), new_m2=round(new_a, 1), slot_added=not had and new_a > 0))
        if not a.dry:
            w = E.GLBWriter()
            w.mesh(name, prims)
            w.write(U / c["file"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / ("remark_dry.json" if a.dry else "remark.json")).write_text(json.dumps(report, indent=0))
    print(f"[remark] {len(report)} chunks {'would change' if a.dry else 'rewritten'}; road paint "
          f"{sum(r['old_m2'] for r in report):,.0f} m2 -> {sum(r['new_m2'] for r in report):,.0f} m2; "
          f"new paint slot in {sum(r['slot_added'] for r in report)} chunks; {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
