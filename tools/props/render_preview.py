"""Render a prop GLB from four angles into one PNG, on the CPU (no GPU, so it can run beside TRELLIS).

  tools/.venv/bin/python tools/props/render_preview.py assets/raw/chai-stall.glb out.png [--size 384]

Reads plain or quantized GLBs (KHR_mesh_quantization, KHR_texture_transform). Meshopt-compressed
files (the final game props) can't be read here, so preview the uncompressed '-preview.glb' that
optimize.py writes next to them.
"""
import argparse
import io
import json
import math
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load(path):
    b = open(path, "rb").read()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    blob = b[off + 8:off + 8 + struct.unpack("<I", b[off:off + 4])[0]]
    if "EXT_meshopt_compression" in j.get("extensionsRequired", []):
        sys.exit(f"{path}: meshopt-compressed, render the -preview.glb instead")

    def acc(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        dt, n = CT[a["componentType"]], NC[a["type"]]
        stride = v.get("byteStride", 0) or np.dtype(dt).itemsize * n
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        raw = np.frombuffer(blob, np.uint8, count=stride * (a["count"] - 1) + np.dtype(dt).itemsize * n, offset=start)
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], np.dtype(dt).itemsize * n), (stride, 1))
        x = np.ascontiguousarray(rows).view(dt).reshape(a["count"], n).astype(np.float64)
        if a.get("normalized"):
            x = np.maximum(x / np.iinfo(dt).max, -1.0) if np.issubdtype(dt, np.signedinteger) else x / np.iinfo(dt).max
        return x

    def world(ni, parent=np.eye(4)):
        n = j["nodes"][ni]
        m = np.eye(4)
        if "matrix" in n:
            m = np.array(n["matrix"]).reshape(4, 4).T
        else:
            t, s = n.get("translation", [0, 0, 0]), n.get("scale", [1, 1, 1])
            x, y, z, w = n.get("rotation", [0, 0, 0, 1])
            r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                          [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            m[:3, :3] = r * np.array(s)
            m[:3, 3] = t
        m = parent @ m
        out = [(n["mesh"], m)] if "mesh" in n else []
        for c in n.get("children", []):
            out += world(c, m)
        return out

    roots = j["scenes"][j.get("scene", 0)]["nodes"]
    P, U, F, tex = [], [], [], None
    for ni in roots:
        for mi, m in world(ni):
            for p in j["meshes"][mi]["primitives"]:
                pos = acc(p["attributes"]["POSITION"])
                pos = (np.c_[pos, np.ones(len(pos))] @ m.T)[:, :3]
                uv = acc(p["attributes"]["TEXCOORD_0"]) if "TEXCOORD_0" in p["attributes"] else np.zeros((len(pos), 2))
                idx = acc(p["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in p else np.arange(len(pos)).reshape(-1, 3)
                mat = j["materials"][p.get("material", 0)] if j.get("materials") else {}
                bct = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
                if bct:
                    tt = bct.get("extensions", {}).get("KHR_texture_transform")
                    if tt:
                        uv = uv * np.array(tt.get("scale", [1, 1])) + np.array(tt.get("offset", [0, 0]))
                    if tex is None:
                        tx = j["textures"][bct["index"]]
                        src_i = tx.get("source", tx.get("extensions", {}).get("EXT_texture_webp", {}).get("source"))
                        img = j["images"][src_i]
                        v = j["bufferViews"][img["bufferView"]]
                        tex = np.asarray(Image.open(io.BytesIO(blob[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB"), np.float64) / 255
                F.append(idx + sum(len(q) for q in P))
                P.append(pos)
                U.append(uv)
    if tex is None:
        tex = np.full((2, 2, 3), 0.7)
    return np.vstack(P), np.vstack(U), np.vstack(F), tex


def render(P, U, F, tex, yaw, pitch, size):
    c = (P.min(0) + P.max(0)) / 2
    q = P - c
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    q = q @ np.array([[cy, 0, -sy], [0, 1, 0], [sy, 0, cy]]).T          # turn around the vertical axis
    q = q @ np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]]).T          # tilt to look down a bit
    r = np.abs(q[:, :2]).max() * 1.08
    sx = (q[:, 0] / r * 0.5 + 0.5) * size
    sy_ = (0.5 - q[:, 1] / r * 0.5) * size
    z = q[:, 2]
    img = np.ones((size, size, 3)) * np.array([0.86, 0.87, 0.89])
    zb = np.full((size, size), -np.inf)
    th, tw = tex.shape[:2]
    light = np.array([0.4, 0.8, 0.5]) / np.linalg.norm([0.4, 0.8, 0.5])
    for a, b, cc in F:
        xs, ys = sx[[a, b, cc]], sy_[[a, b, cc]]
        x0, x1 = int(max(xs.min(), 0)), int(min(xs.max() + 1, size))
        y0, y1 = int(max(ys.min(), 0)), int(min(ys.max() + 1, size))
        if x0 >= x1 or y0 >= y1:
            continue
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(d) < 1e-12:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
        if not inside.any():
            continue
        zz = w0 * z[a] + w1 * z[b] + w2 * z[cc]
        sub = zb[y0:y1, x0:x1]
        hit = inside & (zz > sub)
        if not hit.any():
            continue
        u = w0 * U[a, 0] + w1 * U[b, 0] + w2 * U[cc, 0]
        v = w0 * U[a, 1] + w1 * U[b, 1] + w2 * U[cc, 1]
        col = tex[np.clip((v % 1) * th, 0, th - 1).astype(int), np.clip((u % 1) * tw, 0, tw - 1).astype(int)]
        n = np.cross(q[b] - q[a], q[cc] - q[a])
        n /= np.linalg.norm(n) + 1e-12
        shade = 0.55 + 0.45 * abs(float(n @ light))
        sub[hit] = zz[hit]
        img[y0:y1, x0:x1][hit] = col[hit] * shade
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("glb")
    ap.add_argument("out")
    ap.add_argument("--size", type=int, default=384)
    ap.add_argument("--title", default=None)
    a = ap.parse_args()
    P, U, F, tex = load(a.glb)
    views = [(-0.6, 0.35, "3/4 front"), (0.0, 0.1, "front"), (math.pi / 2, 0.1, "side"), (math.pi + 0.6, 0.35, "3/4 back")]
    sheet = Image.new("RGB", (a.size * 4, a.size + 28), (255, 255, 255))
    dr = ImageDraw.Draw(sheet)
    for i, (yaw, pitch, name) in enumerate(views):
        sheet.paste(Image.fromarray(render(P, U, F, tex, yaw, pitch, a.size)), (i * a.size, 28))
        dr.text((i * a.size + 8, 34), name, fill=(90, 90, 90))
    size = P.max(0) - P.min(0)
    dr.text((8, 8), f"{a.title or a.glb.split('/')[-1]}   {len(F):,} triangles", fill=(20, 20, 20))
    sheet.save(a.out)
    print(f"{a.out}: {len(F):,} tris, box {size[0]:.2f} x {size[1]:.2f} x {size[2]:.2f}")


if __name__ == "__main__":
    main()
