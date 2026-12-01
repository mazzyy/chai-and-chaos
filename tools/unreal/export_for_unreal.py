"""Package the built world for Unreal Engine 5 (run outside Unreal, after tools/map/build.py).

  tools/.venv/bin/python tools/unreal/export_for_unreal.py

Writes build/unreal/:
  chunks/*.glb, tiles/*.glb   same meshes as the web build, rewritten for Unreal's glTF importer:
                              float normals (no KHR_mesh_quantization), facade data moved from the
                              custom _FACADE attribute into TEXCOORD_1 (Unreal drops custom attributes)
  props/*.glb                 tree, palm, street light, water tanks, calibration triangle
  textures/                   PBR textures + T_FacadeAtlas.png (4x4 atlas of the facade layers)
  world.json                  grid, origin, regions, chunk/tile list, every instance (metres, east/south)

The in-editor script tools/unreal/import_world.py reads this folder.
"""
import io
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / "assets" / "game" / "world"
TEX = ROOT / "assets" / "game" / "textures"
OUT = ROOT / "build" / "unreal"

CTYPE = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


# ------------------------------------------------------------------ GLB io
def read_glb(path):
    b = path.read_bytes()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl = struct.unpack("<I", b[off:off + 4])[0]
    return j, b[off + 8:off + 8 + bl]


def accessor(j, blob, i):
    a = j["accessors"][i]
    v = j["bufferViews"][a["bufferView"]]
    dt = np.dtype(CTYPE[a["componentType"]])
    n, k = a["count"], NCOMP[a["type"]]
    start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = v.get("byteStride", dt.itemsize * k)
    raw = np.frombuffer(blob, np.uint8, count=stride * (n - 1) + dt.itemsize * k, offset=start)
    rows = np.lib.stride_tricks.as_strided(raw, shape=(n, dt.itemsize * k), strides=(stride, 1))
    arr = np.ascontiguousarray(rows).view(dt).reshape(n, k)
    if a.get("normalized"):
        if dt == np.int8:
            arr = np.maximum(arr.astype(np.float32) / 127.0, -1.0)
        elif dt == np.uint8:
            arr = arr.astype(np.float32) / 255.0
    return arr


class GLBWriter:
    def __init__(self):
        self.blob = bytearray()
        self.j = {"asset": {"version": "2.0", "generator": "jinnistan-unreal-export",
                            "copyright": "© OpenStreetMap contributors (ODbL)"},
                  "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [], "meshes": [], "materials": [],
                  "accessors": [], "bufferViews": [], "buffers": [{"byteLength": 0}]}
        self.mat_index = {}

    def _view(self, data, target=None):
        while len(self.blob) % 4:
            self.blob.append(0)
        v = {"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data)}
        if target:
            v["target"] = target
        self.blob.extend(data)
        self.j["bufferViews"].append(v)
        return len(self.j["bufferViews"]) - 1

    def acc(self, arr, ctype, typ, target=34962, normalized=False, minmax=False):
        arr = np.ascontiguousarray(arr)
        a = {"bufferView": self._view(arr.tobytes(), target), "componentType": ctype, "count": int(len(arr)), "type": typ}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"] = arr.min(0).astype(float).tolist()
            a["max"] = arr.max(0).astype(float).tolist()
        self.j["accessors"].append(a)
        return len(self.j["accessors"]) - 1

    def material(self, name, spec):
        if name in self.mat_index:
            return self.mat_index[name]
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": list(spec.get("color", (1, 1, 1, 1))),
                                                    "metallicFactor": spec.get("metallic", 0.0),
                                                    "roughnessFactor": spec.get("roughness", 0.9)}}
        if "image" in spec:
            data, mime = spec["image"]
            self.j.setdefault("images", []).append({"bufferView": self._view(data), "mimeType": mime})
            self.j.setdefault("samplers", [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}])
            self.j.setdefault("textures", []).append({"sampler": 0, "source": len(self.j["images"]) - 1})
            m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": len(self.j["textures"]) - 1}
        if spec.get("mask"):
            m["alphaMode"], m["alphaCutoff"] = "MASK", spec["mask"]
        if spec.get("doubleSided"):
            m["doubleSided"] = True
        if spec.get("emissive"):
            m["emissiveFactor"] = list(spec["emissive"])
        self.j["materials"].append(m)
        self.mat_index[name] = len(self.j["materials"]) - 1
        return self.mat_index[name]

    def mesh(self, name, prims):
        """prims: list of dict(pos, nrm, uv0, uv1?, col?, idx, material=(name, spec))"""
        out = []
        for p in prims:
            attrs = {"POSITION": self.acc(p["pos"].astype(np.float32), 5126, "VEC3", minmax=True),
                     "NORMAL": self.acc(p["nrm"].astype(np.float32), 5126, "VEC3"),
                     "TEXCOORD_0": self.acc(p["uv0"].astype(np.float32), 5126, "VEC2")}
            if p.get("uv1") is not None:
                attrs["TEXCOORD_1"] = self.acc(p["uv1"].astype(np.float32), 5126, "VEC2")
            if p.get("col") is not None:
                # accessor() returns normalised colours as 0..1 floats: scale back to bytes (a plain uint8 cast made all ground black)
                col = p["col"]
                if col.dtype.kind == "f":
                    col = np.clip(np.round(col * 255.0), 0, 255)
                attrs["COLOR_0"] = self.acc(col.astype(np.uint8), 5121, "VEC4", normalized=True)
            out.append({"attributes": attrs, "indices": self.acc(p["idx"].astype(np.uint32).ravel(), 5125, "SCALAR", 34963),
                        "material": self.material(*p["material"])})
        self.j["meshes"].append({"name": name, "primitives": out})
        self.j["nodes"].append({"name": name, "mesh": len(self.j["meshes"]) - 1})

    def write(self, path):
        while len(self.blob) % 4:
            self.blob.append(0)
        self.j["buffers"][0]["byteLength"] = len(self.blob)
        js = json.dumps(self.j, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.blob)))
            f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            f.write(struct.pack("<II", len(self.blob), 0x004E4942) + bytes(self.blob))


def convert_glb(src, dst, name):
    j, blob = read_glb(src)
    w = GLBWriter()
    prims = []
    for p in j["meshes"][0]["primitives"]:
        at = p["attributes"]
        mat = j["materials"][p["material"]]["name"]
        uv1 = None
        if "_FACADE" in at:
            f = accessor(j, blob, at["_FACADE"]).astype(np.float32)
            # x = family + seed (fraction), y = ground family + 1 (0 = none) + 8 * (door bay + 1, 0 = no door)
            uv1 = np.column_stack([f[:, 0] + np.minimum(f[:, 2] / 255.0, 0.98), f[:, 1] + 8.0 * f[:, 3]])
        prims.append({"pos": accessor(j, blob, at["POSITION"]), "nrm": accessor(j, blob, at["NORMAL"]),
                      "uv0": accessor(j, blob, at["TEXCOORD_0"]), "uv1": uv1,
                      "col": accessor(j, blob, at["COLOR_0"]) if "COLOR_0" in at else None,
                      "idx": accessor(j, blob, p["indices"]), "material": (mat, {})})
    w.mesh(name, prims)
    w.write(dst)


# ------------------------------------------------------------ prop models
def _cyl(r0, r1, h, sides, y0=0.0, x=0.0, z=0.0):
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    pos, nrm, uv, idx = [], [], [], []
    for i in range(sides):
        j = (i + 1) % sides
        for (aa, rr, yy, u, v) in ((a[i], r0, y0, i / sides, 0), (a[j], r0, y0, (i + 1) / sides, 0),
                                   (a[j], r1, y0 + h, (i + 1) / sides, 1), (a[i], r1, y0 + h, i / sides, 1)):
            pos.append((x + math.cos(aa) * rr, yy, z + math.sin(aa) * rr))
            nrm.append((math.cos(aa), 0, math.sin(aa)))
            uv.append((u, v))
        b = i * 4
        idx += [(b, b + 2, b + 1), (b, b + 3, b + 2)]
    # caps
    for yy, ny, rr in ((y0, -1, r0), (y0 + h, 1, r1)):
        c = len(pos)
        pos.append((x, yy, z)); nrm.append((0, ny, 0)); uv.append((0.5, 0.5))
        for i in range(sides):
            pos.append((x + math.cos(a[i]) * rr, yy, z + math.sin(a[i]) * rr)); nrm.append((0, ny, 0)); uv.append((0.5, 0.5))
        for i in range(sides):
            p1, p2 = c + 1 + i, c + 1 + (i + 1) % sides
            idx.append((c, p1, p2) if ny > 0 else (c, p2, p1))
    return np.array(pos), np.array(nrm), np.array(uv), np.array(idx)


def _box(cx, cy, cz, sx, sy, sz):
    pos, nrm, uv, idx = [], [], [], []
    for axis in range(3):
        for s in (-1, 1):
            n = [0, 0, 0]; n[axis] = s
            u_ax, v_ax = [a for a in range(3) if a != axis]
            b = len(pos)
            for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [0, 0, 0]; p[axis] = s; p[u_ax] = du; p[v_ax] = dv
                pos.append((cx + p[0] * sx / 2, cy + p[1] * sy / 2, cz + p[2] * sz / 2)); nrm.append(n); uv.append(((du + 1) / 2, (dv + 1) / 2))
            idx += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return _fix_winding(np.array(pos, float), np.array(nrm, float), np.array(uv, float), np.array(idx))


def _fix_winding(pos, nrm, uv, idx):
    a, b, c = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    fn = np.cross(b - a, c - a)
    flip = (fn * nrm[idx[:, 0]]).sum(1) < 0
    idx = idx.copy()
    idx[flip] = idx[flip][:, [0, 2, 1]]
    return pos, nrm, uv, idx


def _merge(parts):
    pos, nrm, uv, idx, n = [], [], [], [], 0
    for p, nr, u, i in parts:
        pos.append(p); nrm.append(nr); uv.append(u); idx.append(i + n); n += len(p)
    return np.concatenate(pos), np.concatenate(nrm), np.concatenate(uv), np.concatenate(idx)


def _icosphere(r, cx, cy, cz, rng):
    t = (1 + 5 ** 0.5) / 2
    v = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                  (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
    f = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    verts = [tuple(x / np.linalg.norm(x)) for x in v]
    cache, faces = {}, []

    def mid(a, b):
        k = tuple(sorted((a, b)))
        if k not in cache:
            m = (np.array(verts[a]) + np.array(verts[b])) / 2
            verts.append(tuple(m / np.linalg.norm(m)))
            cache[k] = len(verts) - 1
        return cache[k]
    for a, b, c in f:
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    d = np.array(verts)
    d *= (0.85 + rng.random(len(d)) * 0.3)[:, None]
    nrm = d / np.linalg.norm(d, axis=1, keepdims=True)
    uv = np.column_stack([(np.arctan2(nrm[:, 2], nrm[:, 0]) / math.pi + 1) * 1.5, nrm[:, 1] * 1.5 + 1.5])
    pos = d * r + np.array([cx, cy, cz])
    return _fix_winding(pos, nrm, uv, np.array(faces))


def _card(c, right, up, uvflip=False):
    """One double-sided quad (billboard) given centre and half-right / half-up vectors."""
    r, u = np.asarray(right, float), np.asarray(up, float)
    c = np.asarray(c, float)
    pos = np.array([c - r - u, c + r - u, c + r + u, c - r + u])
    n = np.cross(r, u); n = n / (np.linalg.norm(n) + 1e-9)
    nrm = np.tile(n, (4, 1))
    uv = np.array([[0, 1], [1, 1], [1, 0], [0, 0]], float)
    if uvflip:
        uv = uv[:, ::-1].copy()
    idx = np.array([[0, 1, 2], [0, 2, 3]])
    return pos, nrm, uv, idx


def _leaf_clump(centers, rng, uvflip=False):
    """For each (x,y,z,size) emit two crossed vertical cards -> a soft volumetric leaf cluster."""
    parts = []
    for x, y, z, sz in centers:
        a = rng.uniform(0, math.pi)
        for da in (0.0, math.pi / 2):
            ca, sa = math.cos(a + da), math.sin(a + da)
            tilt = (rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18))
            right = (ca * sz, 0.0, sa * sz)
            up = (tilt[0] * sz, sz * rng.uniform(0.9, 1.1), tilt[1] * sz)
            parts.append(_card((x, y, z), right, up, uvflip))
    return _merge(parts)


def props(out):
    leaves = (TEX / "leaves.png").read_bytes()
    grass_tex = (TEX / "grass.png").read_bytes()
    frond = (TEX / "frond.png").read_bytes()
    rng = np.random.default_rng(7)
    # broadleaf tree (neem/peepal), unit height 1 (scaled per instance): tapered trunk, a few boughs,
    # and a canopy of alpha-cut leaf cards so the silhouette reads as real foliage, not a green ball
    w = GLBWriter()
    trunk = _cyl(0.055, 0.03, 0.46, 7)
    boughs = []
    for k in range(4):
        a = k / 4 * 2 * math.pi + rng.uniform(-0.3, 0.3)
        bx, bz = math.cos(a), math.sin(a)
        seg = _cyl(0.028, 0.016, 0.22, 5, 0.4, 0.0, 0.0)
        pos = seg[0].copy()
        pos[:, 0] += bx * (pos[:, 1] - 0.4) * 0.9
        pos[:, 2] += bz * (pos[:, 1] - 0.4) * 0.9
        boughs.append((pos, seg[1], seg[2], seg[3]))
    bark = _merge([trunk, *boughs])
    centers = []
    for _ in range(26):
        a = rng.uniform(0, 2 * math.pi)
        rr = (rng.random() ** 0.5) * 0.34
        cx, cz = math.cos(a) * rr, math.sin(a) * rr
        cy = 0.66 + rng.uniform(-0.12, 0.16) - (rr * 0.25)
        centers.append((cx, cy, cz, rng.uniform(0.17, 0.26)))
    canopy = _leaf_clump(centers, rng)
    w.mesh("SM_Tree", [
        {"pos": bark[0], "nrm": bark[1], "uv0": bark[2], "idx": bark[3], "material": ("M_Bark", {"color": (0.33, 0.25, 0.18, 1)})},
        {"pos": canopy[0], "nrm": canopy[1], "uv0": canopy[2], "idx": canopy[3], "material": ("M_Foliage", {"image": (leaves, "image/png"), "mask": 0.35, "doubleSided": True})},
    ])
    w.write(out / "SM_Tree.glb")
    # bush / shrub: a squat dome of the same leaf cards, no visible trunk
    w = GLBWriter()
    bc = []
    for _ in range(9):
        a = rng.uniform(0, 2 * math.pi)
        rr = (rng.random() ** 0.5) * 0.4
        bc.append((math.cos(a) * rr, 0.28 + rng.uniform(-0.12, 0.14), math.sin(a) * rr, rng.uniform(0.2, 0.3)))
    bush = _leaf_clump(bc, rng)
    w.mesh("SM_Bush", [
        {"pos": bush[0], "nrm": bush[1], "uv0": bush[2], "idx": bush[3], "material": ("M_Foliage", {"image": (leaves, "image/png"), "mask": 0.35, "doubleSided": True})},
    ])
    w.write(out / "SM_Bush.glb")
    # grass tuft: a few crossed blade cards rising from the ground (unit height ~1)
    w = GLBWriter()
    gparts = []
    for _ in range(5):
        a = rng.uniform(0, math.pi)
        ox, oz = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)
        hh = rng.uniform(0.4, 0.55)
        for da in (0.0, math.pi / 2):
            ca, sa = math.cos(a + da), math.sin(a + da)
            right = (ca * 0.16, 0.0, sa * 0.16)
            up = (0.0, hh, 0.0)
            gparts.append(_card((ox, hh, oz), right, up))
    grass = _merge(gparts)
    w.mesh("SM_Grass", [
        {"pos": grass[0], "nrm": grass[1], "uv0": grass[2], "idx": grass[3], "material": ("M_FoliageGrass", {"image": (grass_tex, "image/png"), "mask": 0.3, "doubleSided": True})},
    ])
    w.write(out / "SM_Grass.glb")
    # palm
    w = GLBWriter()
    segs, parts = 8, []
    pts = [(math.sin(t * 1.4) * 0.08, t * 0.92) for t in np.linspace(0, 1, segs + 1)]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        parts.append(_cyl(0.028, 0.024, y1 - y0, 6, y0, x0, 0))
    ptr = _merge(parts)
    top = pts[-1]
    fpos, fnrm, fuv, fidx = [], [], [], []
    for k in range(11):
        a = k / 11 * 2 * math.pi + (k % 2) * 0.2
        L = 0.42 + (k % 3) * 0.04
        b = len(fpos)
        for s in range(7):
            t = s / 6
            r = t * L
            y = top[1] + 0.12 * math.sin(t * math.pi) - t * t * 0.28
            wd = 0.075 * math.sin(math.pi * min(1, t * 1.1 + 0.05))
            cx, cz = top[0] + math.cos(a) * r, math.sin(a) * r
            px, pz = -math.sin(a) * wd, math.cos(a) * wd
            fpos += [(cx - px, y, cz - pz), (cx + px, y, cz + pz)]
            fnrm += [(0, 1, 0), (0, 1, 0)]
            fuv += [(0, t), (1, t)]
            if s < 6:
                q = b + s * 2
                fidx += [(q, q + 1, q + 2), (q + 1, q + 3, q + 2)]
    fr = _fix_winding(np.array(fpos), np.array(fnrm, float), np.array(fuv), np.array(fidx))
    w.mesh("SM_Palm", [
        {"pos": ptr[0], "nrm": ptr[1], "uv0": ptr[2], "idx": ptr[3], "material": ("M_PalmBark", {"color": (0.48, 0.4, 0.31, 1)})},
        {"pos": fr[0], "nrm": fr[1], "uv0": fr[2], "idx": fr[3], "material": ("M_Frond", {"image": (frond, "image/png"), "mask": 0.4, "doubleSided": True})},
    ])
    w.write(out / "SM_Palm.glb")
    # street light: +x points over the road
    w = GLBWriter()
    pole = _merge([_cyl(0.11, 0.07, 9.0, 8), _box(0.95, 8.8, 0, 1.9, 0.09, 0.09)])
    head = _box(1.75, 8.68, 0, 0.7, 0.16, 0.28)
    w.mesh("SM_StreetLight", [
        {"pos": pole[0], "nrm": pole[1], "uv0": pole[2], "idx": pole[3], "material": ("M_LightPole", {"color": (0.45, 0.47, 0.49, 1), "metallic": 0.6, "roughness": 0.45})},
        {"pos": head[0], "nrm": head[1], "uv0": head[2], "idx": head[3], "material": ("M_LampHead", {"color": (0.95, 0.93, 0.88, 1), "emissive": (1.0, 0.76, 0.48)})},
    ])
    w.write(out / "SM_StreetLight.glb")
    # roof water tanks (radius 1 m, height 1 m), one asset per colour
    for name, col in (("SM_Tank_Black", (0.03, 0.03, 0.035, 1)), ("SM_Tank_Blue", (0.05, 0.12, 0.35, 1)), ("SM_Tank_White", (0.75, 0.74, 0.7, 1))):
        w = GLBWriter()
        c = _cyl(1, 1, 1, 10)
        w.mesh(name, [{"pos": c[0], "nrm": c[1], "uv0": c[2], "idx": c[3], "material": (f"M_{name[3:]}", {"color": col, "roughness": 0.5})}])
        w.write(out / f"{name}.glb")
    # calibration: lets the in-editor script measure how the importer maps glTF axes and units
    w = GLBWriter()
    pos = np.array([(0, 0, 0), (10, 0, 0), (0, 0, 20), (0, 5, 0)], float)  # 10 m east, 20 m south, 5 m up
    w.mesh("SM_Calibration", [{"pos": pos, "nrm": np.tile((0, 1, 0), (4, 1)), "uv0": np.zeros((4, 2)),
                               "idx": np.array([(0, 2, 1), (0, 1, 3)]), "material": ("M_Calibration", {})}])
    w.write(out / "SM_Calibration.glb")


# ---------------------------------------------------------------- textures
def textures(out):
    out.mkdir(parents=True, exist_ok=True)
    for f in TEX.glob("*.jpg"):
        shutil.copy(f, out / f.name)
    for name in ("leaves.png", "grass.png", "frond.png"):   # foliage alpha cards for M_Leaves / M_Grass / M_Frond
        if (TEX / name).exists():
            shutil.copy(TEX / name, out / name)
    meta = json.loads((TEX / "facades.json").read_text())
    S, L = meta["size"], meta["layers"]
    arr = np.frombuffer((TEX / "facades.bin").read_bytes(), np.uint8).reshape(L, S, S, 4)
    # square atlas (as many cells per row as needed), 256 px cells: 240 px of content + 8 px wrapped
    # padding so mips don't bleed between styles
    cell, pad = 256, 8
    inner = cell - 2 * pad
    per = math.ceil(math.sqrt(L))
    atlas = np.zeros((cell * per, cell * per, 4), np.uint8)
    for i in range(L):
        # layer rows run floor -> ceiling; image rows run top -> bottom, so flip for a normal texture
        # alpha is a material mask, not transparency: resize colour and mask separately
        # (PIL premultiplies RGBA when resampling, which would blacken alpha-0 wall pixels)
        layer = arr[i][::-1]
        rgb = np.asarray(Image.fromarray(np.ascontiguousarray(layer[..., :3])).resize((inner, inner), Image.LANCZOS))
        msk = np.asarray(Image.fromarray(np.ascontiguousarray(layer[..., 3])).resize((inner, inner), Image.NEAREST))
        # alpha >= 1: Unreal's PNG import can overwrite the RGB of fully transparent pixels
        tile = np.dstack([rgb, np.maximum(msk, 1)])
        tile = np.pad(tile, ((pad, pad), (pad, pad), (0, 0)), mode="wrap")
        cx, cy = i % per, i // per
        atlas[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell] = tile
    Image.fromarray(atlas, "RGBA").save(out / "T_FacadeAtlas.png")
    return {"cell": cell, "pad": pad, "size": cell * per, "perRow": per, "families": meta["families"]}


def ground_mesh(out, manifest, ox, oz, half=40000.0):
    """80 km of open ground around the city, with holes over the underpass trenches (SM_Ground.glb).
    Positions are metres from the world origin (east, up, south), like the chunks."""
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    import mapbox_earcut as earcut
    holes = [LineString([(x - ox, z - oz) for x, z in t["pts"]]).buffer(t["r"], cap_style="flat")
             for t in manifest.get("trenches", []) if len(t["pts"]) >= 2]
    g = box(-half, -half, half, half)
    if holes:
        g = g.difference(unary_union(holes))
    polys = list(g.geoms) if hasattr(g, "geoms") else [g]
    P, I, base = [], [], 0
    for poly in polys:
        rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
        verts = np.concatenate(rings)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        tris = np.asarray(earcut.triangulate_float64(verts, ends), np.uint32).reshape(-1, 3)
        P.append(np.stack([verts[:, 0], np.full(len(verts), -0.05), verts[:, 1]], 1))
        I.append(tris + base)
        base += len(verts)
    pos = np.concatenate(P).astype(np.float32)
    idx = np.concatenate(I)
    nrm = np.tile(np.array([[0, 1, 0]], np.float32), (len(pos), 1))
    a, b, c = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    down = np.cross(b - a, c - a)[:, 1] < 0
    idx[down] = idx[down][:, [0, 2, 1]]
    uv = np.stack([pos[:, 0], pos[:, 2]], 1) / 8.0
    w = GLBWriter()
    w.mesh("SM_Ground", [{"pos": pos, "nrm": nrm, "uv0": uv, "idx": idx, "material": ("M_Ground", {"color": (0.6, 0.5, 0.4, 1)})}])
    w.write(out / "SM_Ground.glb")
    print(f"[unreal] ground: {len(idx)} triangles, {len(holes)} underpass openings")


# --------------------------------------------------------------- world.json
def main():
    manifest = json.loads((WORLD / "manifest.json").read_text())
    cs, ts = manifest["grid"]["chunkSize"], manifest["grid"]["tileSize"]
    if OUT.exists():
        shutil.rmtree(OUT)
    for sub in ("chunks", "tiles", "props", "textures"):
        (OUT / sub).mkdir(parents=True)
    full = [r for r in manifest["regions"] if r["detail"] == "full"]
    # world origin: centre of all full regions, snapped to the chunk grid (metres, east/south)
    ox = round(sum(r["center"][0] for r in full) / len(full) / cs) * cs
    oz = round(sum(r["center"][1] for r in full) / len(full) / cs) * cs

    chunks, inst = [], {"tree": [], "palm": [], "bush": [], "grass": [], "light": [], "tank": []}
    for i, c in enumerate(manifest["chunks"]):
        e0, s0 = c["x"] * cs, c["z"] * cs
        regions = [r["id"] for r in full if r["bounds"][0] - cs <= e0 <= r["bounds"][2] and r["bounds"][1] - cs <= s0 <= r["bounds"][3]]
        entry = {"x": c["x"], "z": c["z"], "east": e0 - ox, "south": s0 - oz, "regions": regions}
        if c.get("file"):
            name = f"SM_Chunk_{c['x']}_{c['z']}".replace("-", "m")
            convert_glb(WORLD / c["file"], OUT / "chunks" / f"{name}.glb", name)
            entry["file"] = f"chunks/{name}.glb"
        chunks.append(entry)
        if c.get("inst"):
            d = json.loads((WORLD / c["inst"]).read_text())
            bx, bz = e0 - ox, s0 - oz
            for x, z, h, kind, seed in d.get("trees", []):
                key = {1: "palm", 2: "bush", 3: "grass"}.get(kind, "tree")
                inst[key].append([round(bx + x, 2), round(bz + z, 2), h, round(seed, 3)])
            for x, z, yaw in d.get("lights", []):
                inst["light"].append([round(bx + x, 2), round(bz + z, 2), yaw])
            for x, z, y, r, h, col in d.get("tanks", []):
                inst["tank"].append([round(bx + x, 2), round(bz + z, 2), y, r, h, col])
        if (i + 1) % 100 == 0:
            print(f"[unreal] {i + 1}/{len(manifest['chunks'])} chunks")
    tiles = []
    for t in manifest["tiles"]:
        name = f"SM_Tile_{t['x']}_{t['z']}".replace("-", "m")
        convert_glb(WORLD / t["file"], OUT / "tiles" / f"{name}.glb", name)
        tiles.append({"x": t["x"], "z": t["z"], "east": t["x"] * ts - ox, "south": t["z"] * ts - oz, "file": f"tiles/{name}.glb"})
    props(OUT / "props")
    ground_mesh(OUT / "props", manifest, ox, oz)
    atlas = textures(OUT / "textures")
    from export_extras import export_extras
    extras = export_extras(OUT, WORLD, manifest, ox, oz, GLBWriter, _fix_winding)
    world = {
        "credit": manifest["credit"], "grid": manifest["grid"], "origin": {"east": ox, "south": oz},
        "note": "Positions are metres from origin: east, south. Chunk/tile meshes have their pivot at the chunk's north-west corner.",
        "regions": [{**r, "center": [r["center"][0] - ox, r["center"][1] - oz]} for r in manifest["regions"]],
        "chunks": chunks, "tiles": tiles, "facadeAtlas": atlas, "instances": inst, **extras,
    }
    (OUT / "world.json").write_text(json.dumps(world, separators=(",", ":")))
    print(f"[unreal] {sum(1 for c in chunks if 'file' in c)} chunks, {len(tiles)} tiles, "
          + ", ".join(f"{len(v):,} {k}s" for k, v in inst.items()) + f" -> {OUT}")
    print(f"[unreal] extras: {len(extras['propMeshes'])} prop/detail meshes, "
          + ", ".join(f"{len(v):,} {k}" for k, v in extras["props"].items())
          + f"; {sum(s['count'] for s in extras['signs']):,} signs in {len(extras['signs'])} meshes; "
          + f"{len(extras['setpieces'])} set pieces")


if __name__ == "__main__":
    sys.exit(main())
