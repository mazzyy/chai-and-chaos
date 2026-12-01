"""Unreal export of everything placed on top of the city meshes (called by export_for_unreal.py).

  props/SM_<Prop>.glb        TRELLIS street props, already at game size, standing on their pivot,
                             facing +X (the yaw in world.json turns +X)
  props/SM_<Detail>.glb      balcony, AC, door styles, gate: pivot on the wall face, +X out of the wall
  setpieces/SM_<Id>.glb      set pieces and landmarks at real scale, pivot on the pavement
  signs/SM_Signs_<chunk>.glb all shop signboards of a chunk as one mesh (one draw call per chunk)

Sources are the uncompressed bakes in assets/raw/<id>.baked.glb (Unreal's glTF importer can't read the
meshopt-compressed game files). Transforms match src/world/instances.js and WorldStreamer.js exactly.
"""
import json
import math
import struct
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "assets" / "raw"
GAMEPROPS = ROOT / "assets" / "game" / "props"
TEX = ROOT / "assets" / "game" / "textures"

# == PROP_SPECS in src/world/instances.js
PROP_SPECS = {"chai-stall": {"height": 1.35, "turn": math.pi / 2}, "charpai": {"length": 1.9},
              "dish-antenna": {"height": 1.3}, "food-cart": {"height": 1.7}, "pmt-transformer": {"height": 9.0},
              "plastic-chair": {"height": 0.82, "turn": math.pi / 2}, "plastic-table": {"height": 0.72},
              "tomb-panel": {"height": 1.1}, "street-light": {"height": 9.0}}
# == DETAIL_MODELS in src/world/instances.js
DETAIL_SPECS = {"balcony": {"file": "balcony", "width": 2.6, "x0": 0, "y0": -0.06},
                "ac": {"file": "ac-unit", "height": 0.75, "x0": 0, "y0": -0.12},
                "door": {"file": "door", "height": 2.35, "x0": -0.03, "y0": 0},
                "door-wood": {"file": "door-wood", "height": 2.35, "x0": -0.03, "y0": 0},
                "door-carved": {"file": "door-carved", "height": 2.7, "x0": -0.03, "y0": 0},
                "door-steel": {"file": "door-steel", "height": 2.25, "x0": -0.03, "y0": 0},
                "gate": {"file": "gate", "height": 2.6, "x0": 0, "y0": 0}}
DOOR_MIX = [("door-wood", 5), ("door-steel", 2), ("door", 2), ("door-carved", 1)]
STONE_FAMILY = 1


def pascal(s):
    return "".join(w.capitalize() for w in s.replace("_", "-").split("-"))


def read_baked(path):
    """Our own baked format: one primitive, float POSITION/NORMAL/TEXCOORD_0, uint32 indices, one JPEG."""
    b = path.read_bytes()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    blob = b[off + 8:off + 8 + struct.unpack("<I", b[off:off + 4])[0]]

    def acc(i, n, dt):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        return np.frombuffer(blob, dt, a["count"] * n, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, n).copy()
    p = j["meshes"][0]["primitives"][0]
    pos = acc(p["attributes"]["POSITION"], 3, np.float32).astype(np.float64)
    nrm = acc(p["attributes"]["NORMAL"], 3, np.float32).astype(np.float64)
    uv = acc(p["attributes"]["TEXCOORD_0"], 2, np.float32)
    idx = acc(p["indices"], 1, np.uint32).reshape(-1, 3)
    img = j["images"][0]
    v = j["bufferViews"][img["bufferView"]]
    jpeg = blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]
    return pos, nrm, uv, idx, (bytes(jpeg), img.get("mimeType", "image/jpeg"))


def rot_y(v, t):
    """three.js Object3D.rotateY / Matrix4.makeRotationY applied to row vectors."""
    c, s = math.cos(t), math.sin(t)
    out = v.copy()
    out[:, 0] = v[:, 0] * c + v[:, 2] * s
    out[:, 2] = -v[:, 0] * s + v[:, 2] * c
    return out


def write_one(GLBWriter, path, name, pos, nrm, uv, idx, image, mat):
    w = GLBWriter()
    w.mesh(name, [{"pos": pos, "nrm": nrm, "uv0": uv, "idx": idx,
                   "material": (mat, {"image": image, "roughness": 0.8})}])
    w.write(path)


def normalize_prop(pos, nrm, spec):
    if spec.get("turn"):
        pos, nrm = rot_y(pos, spec["turn"]), rot_y(nrm, spec["turn"])
    lo, hi = pos.min(0), pos.max(0)
    c = (lo + hi) / 2
    pos = pos - np.array([c[0], lo[1], c[2]])
    h = hi[1] - lo[1]
    k = spec["height"] / h if "height" in spec else spec["length"] / max(hi[0] - lo[0], hi[2] - lo[2])
    return pos * k, nrm


def fit_detail(pos, nrm, spec):
    pos, nrm = rot_y(pos, math.pi / 2), rot_y(nrm, math.pi / 2)
    lo, hi = pos.min(0), pos.max(0)
    k = spec["height"] / (hi[1] - lo[1]) if "height" in spec else spec["width"] / (hi[2] - lo[2])
    pos = pos * k
    lo, hi = pos.min(0), pos.max(0)
    return pos + np.array([spec["x0"] - lo[0], spec["y0"] - lo[1], -(lo[2] + hi[2]) / 2]), nrm


def pick_door(x, z, fam, ready):
    if fam == STONE_FAMILY and "door-carved" in ready:
        return "door-carved"
    opts = [(n, w) for n, w in DOOR_MIX if n in ready]
    if not opts:
        return None
    r = (abs(math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1) * sum(w for _, w in opts)
    for n, w in opts:
        r -= w
        if r < 0:
            return n
    return opts[0][0]


def sign_mesh(signs):
    """signs: [(x, z, y, yaw, cell, width)] chunk-local -> quads into the 4 x 16 sign atlas."""
    P, N, U, I = [], [], [], []
    for x, z, y, yaw, k, w in signs:
        h = w / 4
        local = np.array([[0.0, h / 2, w / 2], [0.0, h / 2, -w / 2], [0.0, -h / 2, -w / 2], [0.0, -h / 2, w / 2]])
        q = rot_y(local, yaw) + np.array([x, y, z])
        n = rot_y(np.array([[1.0, 0.0, 0.0]]), yaw).repeat(4, 0)
        col, row = int(k) % 4, int(k) // 4
        u0, u1 = col / 4, (col + 1) / 4
        v0, v1 = row / 16, (row + 1) / 16            # glTF v = 0 at the top of the image
        b = len(P) * 4
        P.append(q); N.append(n)
        U.append(np.array([[u0, v0], [u1, v0], [u1, v1], [u0, v1]]))
        I.append(np.array([[b, b + 2, b + 1], [b, b + 3, b + 2]]))
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(I)


def export_extras(out, world_dir, manifest, ox, oz, GLBWriter, fix_winding):
    """Write props/details/setpieces/signs, return the extra world.json sections."""
    cs = manifest["grid"]["chunkSize"]
    kinds = manifest.get("propKinds", [])
    (out / "setpieces").mkdir(parents=True, exist_ok=True)
    (out / "signs").mkdir(parents=True, exist_ok=True)
    approved = {p.stem for p in GAMEPROPS.glob("*.glb")}

    meshes = {}
    for name, spec in PROP_SPECS.items():
        src = RAW / f"{name}.baked.glb"
        if name in approved and src.exists():
            pos, nrm, uv, idx, img = read_baked(src)
            pos, nrm = normalize_prop(pos, nrm, spec)
            pos, nrm, uv, idx = fix_winding(pos, nrm, uv, idx)
            sm = f"SM_{pascal(name)}"
            write_one(GLBWriter, out / "props" / f"{sm}.glb", sm, pos, nrm, uv, idx, img, f"M_{pascal(name)}")
            meshes[name] = f"props/{sm}.glb"
    for part, spec in DETAIL_SPECS.items():
        src = RAW / f"{spec['file']}.baked.glb"
        if spec["file"] in approved and src.exists():
            pos, nrm, uv, idx, img = read_baked(src)
            pos, nrm = fit_detail(pos, nrm, spec)
            pos, nrm, uv, idx = fix_winding(pos, nrm, uv, idx)
            sm = f"SM_{pascal(part)}"
            write_one(GLBWriter, out / "props" / f"{sm}.glb", sm, pos, nrm, uv, idx, img, f"M_{pascal(part)}")
            meshes[part] = f"props/{sm}.glb"
    ready_doors = {k for k in meshes if k.startswith("door")}

    # set pieces and landmarks: bake scale and anchor, keep position + yaw for placement
    sp_meshes = {}
    for i, sp in enumerate(manifest.get("setpieces", [])):
        src = RAW / f"{Path(sp['file']).stem}.baked.glb"
        spec = json.loads((ROOT / "world" / "setpieces.json").read_text())
        model = next((s["model"] for s in spec if s["id"] == sp["id"]), None)
        if model:
            src = RAW / f"{Path(model).stem}.baked.glb"
        if not src.exists():
            continue
        sp_meshes[i] = (src, sp)
    setpieces = []

    def emit_setpiece(i, east, south, y, yaw, scale, anchor):
        src, sp = sp_meshes[i]
        sm = f"SM_{pascal(sp['id'])}"
        path = out / "setpieces" / f"{sm}.glb"
        if not path.exists():
            pos, nrm, uv, idx, img = read_baked(src)
            pos = (pos - np.array(anchor)) * scale
            pos, nrm, uv, idx = fix_winding(pos, nrm, uv, idx)
            write_one(GLBWriter, path, sm, pos, nrm, uv, idx, img, f"M_{pascal(sp['id'])}")
        setpieces.append({"id": sp["id"], "file": f"setpieces/{sm}.glb", "east": round(east, 2), "south": round(south, 2),
                          "y": y, "yaw": yaw, "landmark": bool(sp.get("landmark"))})

    for i, sp in enumerate(manifest.get("setpieces", [])):
        lm = sp.get("landmark")
        if lm and i in sp_meshes:
            emit_setpiece(i, lm["x"] - ox, lm["z"] - oz, lm["y"], lm["yaw"], lm["scale"], lm["anchor"])

    inst = {k: [] for k in list(meshes)}
    signs_out = []
    for c in manifest["chunks"]:
        if not c.get("inst"):
            continue
        d = json.loads((world_dir / c["inst"]).read_text())
        bx, bz = c["x"] * cs - ox, c["z"] * cs - oz
        for x, z, y, yaw, k in d.get("props", []):
            name = kinds[k] if k < len(kinds) else None
            if name in inst:
                inst[name].append([round(bx + x, 2), round(bz + z, 2), round(y, 2), round(yaw, 4)])
        chunk_signs = []
        for det in d.get("details", []):
            x, z, y, yaw, kind = det[:5]
            if kind == 4:
                chunk_signs.append((x, z, y, yaw, det[5], det[6]))
                continue
            part = {0: "balcony", 1: "ac", 3: "gate"}.get(kind)
            if kind == 2:
                part = pick_door(bx + x, bz + z, det[5] if len(det) > 5 else 0, ready_doors)
            if part in inst:
                inst[part].append([round(bx + x, 2), round(bz + z, 2), round(y, 2), round(yaw, 4)])
        if chunk_signs:
            pos, nrm, uv, idx = sign_mesh(chunk_signs)
            sm = f"SM_Signs_{c['x']}_{c['z']}".replace("-", "m")
            w = GLBWriter()                    # no embedded image: Unreal assigns the shared M_Signs (T_Signs)
            w.mesh(sm, [{"pos": pos, "nrm": nrm, "uv0": uv, "idx": idx, "material": ("M_Signs", {"roughness": 0.55})}])
            w.write(out / "signs" / f"{sm}.glb")
            signs_out.append({"file": f"signs/{sm}.glb", "east": bx, "south": bz, "count": len(chunk_signs)})
        for x, z, y, yaw, s, ax, ay, az, i in d.get("setpieces", []):
            if i in sp_meshes:
                emit_setpiece(i, bx + x, bz + z, y, yaw, s, [ax, ay, az])
    return {"propMeshes": meshes, "props": inst, "signs": signs_out, "setpieces": setpieces}
