"""Offline Blender check of the street dressing on one spot: bakes the map chunks, the 3D facade units, the dressing
overlays and the dressing instances of a square around (east, south) into build/city/dress_preview/<name>/ and writes
layout.json with cameras; tools/hero/preview.py renders it.
  tools/.venv/bin/python tools/city/dress_preview.py <name> <east> <south> [--half 90] [--old] [--layers roads,plots,...]
  cameras: --cam "name:e,s,h:te,ts,th[:lens]" (repeatable; world metres), or automatic street views"""
import argparse
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path
import numpy as np
import dress_common as D
E = D.E
UNITS = D.ROOT / "build" / "city" / "modules"
MESH_DIRS = {"": D.OUT / "meshes", "P:": D.U / "props", "V:": D.ROOT / "build" / "hero" / "vehicles", "N:": D.ROOT / "build" / "hero" / "vegetation"}


def prims_of(path, cache={}):
    if path not in cache:
        j, blob = E.read_glb(path)
        out = []
        for m_ in j["meshes"]:
            for p in m_["primitives"]:
                at = p["attributes"]
                n = len(E.accessor(j, blob, at["POSITION"]))
                out.append(dict(mat=j["materials"][p["material"]]["name"] if "material" in p else "prop",
                                pos=E.accessor(j, blob, at["POSITION"]).astype(np.float64),
                                nrm=E.accessor(j, blob, at["NORMAL"]).astype(np.float64) if "NORMAL" in at else np.tile([0, 1.0, 0], (n, 1)),
                                uv0=E.accessor(j, blob, at["TEXCOORD_0"]) if "TEXCOORD_0" in at else np.zeros((n, 2)),
                                col=(E.accessor(j, blob, at["COLOR_0"]).astype(np.float64) if "COLOR_0" in at else np.ones((n, 4))),
                                idx=E.accessor(j, blob, p["indices"]).reshape(-1, 3)))
        cache[path] = out
    return cache[path]


class Bake:
    def __init__(self):
        self.acc = defaultdict(lambda: dict(pos=[], nrm=[], uv0=[], col=[], idx=[], n=0))

    def add(self, mat, pos, nrm, uv0, col, idx):
        a = self.acc[mat]
        if col.dtype != np.float64 and col.max() > 1.5:
            col = col / 255.0
        a["idx"].append(idx + a["n"]); a["n"] += len(pos)
        a["pos"].append(pos); a["nrm"].append(nrm); a["uv0"].append(uv0); a["col"].append(col[:, :4] if col.shape[1] >= 4 else np.column_stack([col, np.ones(len(col))]))

    def write(self, name, path):
        if not self.acc:
            return 0
        w = E.GLBWriter()
        w.mesh(name, [dict(pos=np.concatenate(a["pos"]).astype(np.float32), nrm=np.concatenate(a["nrm"]).astype(np.float32),
                           uv0=np.concatenate(a["uv0"]).astype(np.float32), col=np.clip(np.concatenate(a["col"]), 0, 1).astype(np.float32),
                           idx=np.concatenate(a["idx"]).ravel(), material=(m, {"doubleSided": m in ("fabric", "glass", "decal", "wire")}))
                      for m, a in self.acc.items()])
        w.write(path)
        return sum(len(np.concatenate(a["idx"])) for a in self.acc.values())


def place(b, prims, e, s, y, th, so, sa, su, O, tint=None):
    ne, ns = math.cos(th), -math.sin(th)
    te, ts = -ns, ne
    for p in prims:
        P = p["pos"]
        x, yy, z = P[:, 0] * so, P[:, 1] * su, P[:, 2] * sa
        pos = np.column_stack([e - O[0] + ne * x + te * z, y + yy, s - O[1] + ns * x + ts * z])
        N = p["nrm"]
        nrm = np.column_stack([ne * N[:, 0] + te * N[:, 2], N[:, 1], ns * N[:, 0] + ts * N[:, 2]])
        col = p["col"].copy()
        mat = p["mat"]
        if mat in ("skin", "skinstone") and tint is not None:
            col[:, :3] = np.array([(tint >> 16 & 255) / 255, (tint >> 8 & 255) / 255, (tint & 255) / 255]) ** 2.2
        uv = p["uv0"] * np.array([sa, su]) if mat in ("skin", "skinstone", "plaster", "stone") else p["uv0"]
        b.add({"skin": "plaster", "skinstone": "stone"}.get(mat, mat), pos, nrm, uv, col, p["idx"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("east", type=float); ap.add_argument("south", type=float)
    ap.add_argument("--half", type=float, default=90); ap.add_argument("--old", action="store_true")
    ap.add_argument("--layers", default="roads,plots,roofs,vehicles"); ap.add_argument("--cam", action="append", default=[])
    a = ap.parse_args()
    O = (a.east, a.south)
    H = a.half
    area = (a.east - H, a.south - H, a.east + H, a.south + H)
    out = D.ROOT / "build" / "city" / "dress_preview" / (a.name + ("_old" if a.old else ""))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    world = json.loads((D.U / "world.json").read_text())
    plan = json.loads((D.ROOT / "build" / "city" / "plan.json").read_text())
    def near(c, pad=0):
        return c["east"] < area[2] + pad and c["east"] + 400 > area[0] - pad and c["south"] < area[3] + pad and c["south"] + 400 > area[1] - pad
    def keep_xz(pos, pad=12):
        return (np.abs(pos[:, 0]) < H + pad) & (np.abs(pos[:, 2]) < H + pad)
    # map chunks (the strip / cut copies are what the level shows; the preview uses the plain chunk + cut walls ignored)
    b = Bake()
    for c in world["chunks"]:
        if "file" not in c or not near(c, 20):
            continue
        for p in prims_of(D.U / c["file"]):
            pos = p["pos"] + [c["east"] - O[0], 0, c["south"] - O[1]]
            I = p["idx"][keep_xz(pos, 60)[p["idx"]].any(1)]
            if len(I):
                b.add(p["mat"], pos, p["nrm"], p["uv0"], p["col"], I)
        if not a.old:
            f = D.OUT / "overlay" / f"{Path(c['file']).stem}_road.glb"
            for lay in ("road", "plot"):
                f = D.OUT / "overlay" / f"{Path(c['file']).stem}_{lay}.glb"
                if f.exists():
                    for p in prims_of(f):
                        pos = p["pos"] + [c["east"] - O[0], 0, c["south"] - O[1]]
                        I = p["idx"][keep_xz(pos, 60)[p["idx"]].any(1)]
                        if len(I):
                            b.add(p["mat"], pos, p["nrm"], p["uv0"], p["col"], I)
    n_map = b.write("MAP", out / "MAP.glb")
    # facade units
    b = Bake()
    for us in plan["chunks"].values():
        for name, e, s, y, th, sz, sy, tint in us:
            if area[0] - 2 < e < area[2] + 2 and area[1] - 2 < s < area[3] + 2:
                place(b, prims_of(UNITS / f"{name}.glb"), e, s, y, th, 1.0, sz, sy, O, tint)
    n_units = b.write("UNITS", out / "UNITS.glb")
    # props of the map that stand in the area (balconies, tanks, trees...) are left out: the level keeps them
    n_dress = 0
    if not a.old:
        b = Bake()
        for lay in a.layers.split(","):
            f = D.OUT / f"{lay}.json"
            if not f.exists():
                f = D.OUT / f"{lay}_part.json"
            if not f.exists():
                continue
            for it in json.loads(f.read_text())["items"]:
                mesh, e, s, y, th, so, sa, su, tint = it
                if not (area[0] < e < area[2] and area[1] < s < area[3]):
                    continue
                pre = next((k for k in ("P:", "V:", "N:") if mesh.startswith(k)), "")
                path = MESH_DIRS[pre] / f"{mesh[len(pre):]}.glb"
                if path.exists():
                    place(b, prims_of(path), e, s, y, th, so, sa, su, O, tint)
        n_dress = b.write("DRESS", out / "DRESS.glb")
    cams = []
    for cs in a.cam:
        parts = cs.split(":")
        p = [float(x) for x in parts[1].split(",")]; t = [float(x) for x in parts[2].split(",")]
        cams.append(dict(name=parts[0], pos=p, target=t, lens=float(parts[3]) if len(parts) > 3 else 24))
    if not cams:
        cams = [dict(name="aerial", pos=[O[0] - 60, O[1] + 75, 48], target=[O[0], O[1], 2], lens=28)]
    (out / "layout.json").write_text(json.dumps(dict(origin=list(O), line=[list(O), [O[0], O[1] - 1]], cams=cams, preview_ground=True), indent=1))
    print(f"[dress-preview] {out.name}: map {n_map:,} / units {n_units:,} / dress {n_dress:,} triangles, cams {[c['name'] for c in cams]}")


if __name__ == "__main__":
    main()
