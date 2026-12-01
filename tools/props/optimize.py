"""Make a raw TRELLIS GLB game-ready: few triangles, one clean baked texture, meshopt-compressed.

  tools/.venv/bin/python tools/props/optimize.py assets/raw/<id>.glb assets/game/props/<id>.glb --tris 2000 --tex 256

Plain simplification can't get a TRELLIS mesh low: its UV atlas has thousands of tiny islands, and
collapsing edges across them scrambles the texture. So:

1. gltfpack simplifies the shape only (aggressive, texture ignored)
2. xatlas unwraps the low-poly mesh into a fresh, tidy UV atlas
3. every texel of the new atlas takes its colour from the nearest point on the detailed TRELLIS
   surface that faces the same way (a CPU "selected to active" bake)
4. the result is saved uncompressed as assets/raw/<id>.baked.glb (for previews and Unreal),
   meshopt-compressed as the game prop, and rendered from 4 angles to assets/ref/previews/<id>.png
"""
import argparse
import io
import json
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import xatlas
from PIL import Image
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).parent))
import render_preview  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def read(path):
    b = Path(path).read_bytes()
    jl = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20 + jl])
    off = 20 + jl
    bl = struct.unpack("<I", b[off:off + 4])[0]
    return j, b[off + 8:off + 8 + bl]


def write(path, j, blob):
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    blob = bytes(blob) + b"\0" * ((4 - len(blob) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)


def triangles(j):
    n = 0
    for m in j["meshes"]:
        for p in m["primitives"]:
            n += j["accessors"][p["indices"]]["count"] // 3 if "indices" in p else j["accessors"][p["attributes"]["POSITION"]]["count"] // 3
    return n


def face_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    area = np.linalg.norm(n, axis=1)
    return n / (area[:, None] + 1e-12), area / 2


def sample_surface(P, U, F, tex, count, rng):
    """Random points on the detailed mesh, with their texture colour and face normal."""
    fn, area = face_normals(P, F)
    tri = rng.choice(len(F), size=count, p=area / area.sum())
    r1, r2 = rng.random(count), rng.random(count)
    s = np.sqrt(r1)
    w = np.stack([1 - s, s * (1 - r2), s * r2], 1)
    pts = np.einsum("nk,nkd->nd", w, P[F[tri]])
    uv = np.einsum("nk,nkd->nd", w, U[F[tri]])
    th, tw = tex.shape[:2]
    col = tex[np.clip((uv[:, 1] % 1) * th, 0, th - 1).astype(int), np.clip((uv[:, 0] % 1) * tw, 0, tw - 1).astype(int)]
    return pts, col, fn[tri]


def raycast_colors(pos, nrm, hi, reach, K=96, chunk=4000):
    """Colour each texel by what a ray from just outside the low surface hits first on the detailed
    mesh (as a camera would see it): keeps grilles, wires and rope crisp. NaN where nothing is hit."""
    P, U, F, tex, ctree, maxr = hi["P"], hi["U"], hi["F"], hi["tex"], hi["ctree"], hi["maxr"]
    th, tw = tex.shape[:2]
    out = np.full((len(pos), 3), np.nan)
    for s0 in range(0, len(pos), chunk):
        p, n = pos[s0:s0 + chunk], nrm[s0:s0 + chunk]
        _, idx = ctree.query(p, k=K, distance_upper_bound=reach + maxr)
        miss = idx >= len(F)
        idx = np.where(miss, 0, idx)
        tri = P[F[idx]].astype(np.float32)                       # (n, K, 3, 3)
        o = (p + n * reach)[:, None, :].astype(np.float32)
        d = np.broadcast_to(-n[:, None, :], o.shape).astype(np.float32)
        e1, e2 = tri[:, :, 1] - tri[:, :, 0], tri[:, :, 2] - tri[:, :, 0]
        pv = np.cross(d, e2)
        det = (e1 * pv).sum(-1)
        ok = (np.abs(det) > 1e-12) & ~miss
        inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = o - tri[:, :, 0]
        u = (tv * pv).sum(-1) * inv
        qv = np.cross(tv, e1)
        v = (d * qv).sum(-1) * inv
        t = (e2 * qv).sum(-1) * inv
        ok &= (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 2 * reach)
        t = np.where(ok, t, np.inf)
        best = t.argmin(1)
        hit = np.isfinite(t[np.arange(len(t)), best])
        if not hit.any():
            continue
        r = np.flatnonzero(hit)
        ti = idx[r, best[r]]
        bu, bv = u[r, best[r]], v[r, best[r]]
        uv = U[F[ti, 0]] * (1 - bu - bv)[:, None] + U[F[ti, 1]] * bu[:, None] + U[F[ti, 2]] * bv[:, None]
        out[s0 + r] = tex[np.clip((uv[:, 1] % 1) * th, 0, th - 1).astype(int), np.clip((uv[:, 0] % 1) * tw, 0, tw - 1).astype(int)]
    return out


def bake(Pl, Fl, uvl, hi_tree, hi_col, hi_n, size, hi=None):
    """Fill a size x size texture for the low mesh (new UVs) from the detailed surface."""
    fn, _ = face_normals(Pl, Fl)
    pos, nrm, pix = [], [], []
    S = uvl * size
    for f, (a, b, c) in enumerate(Fl):
        xs, ys = S[[a, b, c], 0], S[[a, b, c], 1]
        x0, x1 = int(max(np.floor(xs.min()), 0)), int(min(np.ceil(xs.max()) + 1, size))
        y0, y1 = int(max(np.floor(ys.min()), 0)), int(min(np.ceil(ys.max()) + 1, size))
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if x0 >= x1 or y0 >= y1 or abs(d) < 1e-12:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        w2 = 1 - w0 - w1
        m = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)   # a little past the edge, against seams
        if not m.any():
            continue
        w = np.stack([w0[m], w1[m], w2[m]], 1).clip(0, 1)
        w /= w.sum(1, keepdims=True)
        pos.append(w @ Pl[[a, b, c]])
        nrm.append(np.repeat(fn[f][None], len(w), 0))
        pix.append(np.stack([gy[m].astype(int), gx[m].astype(int)], 1))
    pos, nrm, pix = np.vstack(pos), np.vstack(nrm), np.vstack(pix)
    k = 8
    dist, idx = hi_tree.query(pos, k=k)
    agree = np.einsum("nd,nkd->nk", nrm, hi_n[idx]) > 0.2         # same side of thin panels
    wgt = np.where(agree, 1.0 / (dist + 1e-4), 0.0)
    none = wgt.sum(1) == 0
    wgt[none, 0] = 1.0                                            # nothing faces our way: take the nearest
    col = np.einsum("nk,nkc->nc", wgt, hi_col[idx]) / wgt.sum(1, keepdims=True)
    if hi is not None:                                            # sharper: what a ray actually sees
        rc = raycast_colors(pos, nrm, hi, hi["reach"])
        got = ~np.isnan(rc[:, 0])
        col[got] = rc[got]
    img = np.zeros((size, size, 3))
    filled = np.zeros((size, size), bool)
    img[pix[:, 0], pix[:, 1]] = col
    filled[pix[:, 0], pix[:, 1]] = True
    for _ in range(12):                                           # grow islands outwards (padding)
        if filled.all():
            break
        acc = np.zeros_like(img)
        cnt = np.zeros((size, size))
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            sh = np.roll(np.roll(filled, dy, 0), dx, 1)
            acc += np.roll(np.roll(img, dy, 0), dx, 1) * sh[..., None]
            cnt += sh
        grow = ~filled & (cnt > 0)
        img[grow] = acc[grow] / cnt[grow][:, None]
        filled |= grow
    if not filled.all():
        img[~filled] = img[filled].mean(0)
    return img


def vertex_normals(P, F):
    fn, area = face_normals(P, F)
    vn = np.zeros_like(P)
    for i in range(3):
        np.add.at(vn, F[:, i], fn * area[:, None])
    return vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-12)


def write_shape(path, P, F):
    """Positions + indices only (input for the shape simplifier)."""
    pos = P.astype(np.float32).tobytes()
    idx = F.astype(np.uint32).reshape(-1).tobytes()
    blob = pos + idx
    j = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
         "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": len(P), "type": "VEC3",
                        "min": P.min(0).tolist(), "max": P.max(0).tolist()},
                       {"bufferView": 1, "componentType": 5125, "count": F.size, "type": "SCALAR"}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos), "target": 34962},
                         {"buffer": 0, "byteOffset": len(pos), "byteLength": len(idx), "target": 34963}],
         "buffers": [{"byteLength": len(blob)}]}
    write(path, j, blob)


def write_glb(path, P, N, UV, F, jpeg):
    parts, views, accs = [], [], []

    def add(arr, target, ctype, typ, minmax=False):
        data = arr.tobytes()
        off = sum(len(p) for p in parts)
        parts.append(data + b"\0" * ((4 - len(data) % 4) % 4))
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target:
            v["target"] = target
        views.append(v)
        a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": typ}
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1

    pi = add(P.astype(np.float32), 34962, 5126, "VEC3", True)
    ni = add(N.astype(np.float32), 34962, 5126, "VEC3")
    ui = add(UV.astype(np.float32), 34962, 5126, "VEC2")
    ii = add(F.astype(np.uint32).reshape(-1), 34963, 5125, "SCALAR")
    off = sum(len(p) for p in parts)
    parts.append(jpeg + b"\0" * ((4 - len(jpeg) % 4) % 4))
    views.append({"buffer": 0, "byteOffset": off, "byteLength": len(jpeg)})
    blob = b"".join(parts)
    j = {
        "asset": {"version": "2.0", "generator": "tools/props/optimize.py (TRELLIS rebake)"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": pi, "NORMAL": ni, "TEXCOORD_0": ui}, "indices": ii, "material": 0}]}],
        "materials": [{"name": "baked", "pbrMetallicRoughness": {"baseColorTexture": {"index": 0},
                       "metallicFactor": 0.0, "roughnessFactor": 0.8}}],
        "textures": [{"source": 0, "sampler": 0}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "images": [{"bufferView": len(views) - 1, "mimeType": "image/jpeg"}],
        "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    write(path, j, blob)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--tris", type=int, default=2000)
    ap.add_argument("--tex", type=int, default=256)
    ap.add_argument("--aggressive", action="store_true", help="let the simplifier break topology (if it can't reach --tris)")
    a = ap.parse_args()
    src, dst = Path(a.src), Path(a.dst)
    name = dst.stem
    rng = np.random.default_rng(7)

    P, U, F, tex = render_preview.load(src)
    with tempfile.TemporaryDirectory() as td:
        # shape only, welded: without UV seams the topology-preserving simplifier reaches the target
        # and keeps layered parts (grilles in front of fans, rope on frames) instead of crumpling them
        key = np.round(P / (np.abs(P).max() * 1e-5)).astype(np.int64)
        _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        Pw, Fw = P[first], inv.reshape(-1)[F]
        Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 0] != Fw[:, 2])]
        shape = Path(td) / "shape.glb"
        write_shape(shape, Pw, Fw)
        low = Path(td) / "low.glb"
        ratio = max(0.001, min(1.0, a.tris / max(len(Fw), 1)))
        subprocess.run(["npx", "--no-install", "gltfpack", "-i", str(shape), "-o", str(low), "-si", f"{ratio:.4f}",
                        "-noq"] + (["-sa"] if a.aggressive else []), check=True, cwd=ROOT, capture_output=True)
        Pl, _, Fl, _ = render_preview.load(low)

    atlas = xatlas.Atlas()
    atlas.add_mesh(Pl.astype(np.float32), Fl.astype(np.uint32))
    po = xatlas.PackOptions()
    po.resolution, po.padding, po.bilinear = a.tex, 2, True
    atlas.generate(pack_options=po)
    vmap, Fn, uv = atlas[0]
    Pn = Pl[vmap]

    pts, col, nrm = sample_surface(P, U, F, tex, max(400_000, min(a.tex * a.tex * 6, 4_000_000)), rng)
    cent = P[F].mean(1)
    diag = float(np.linalg.norm(P.max(0) - P.min(0)))
    hi = dict(P=P, U=U, F=F, tex=tex, ctree=cKDTree(cent),
              maxr=float(np.linalg.norm(P[F] - cent[:, None], axis=2).max()), reach=0.025 * diag)
    img = bake(Pn, Fn.astype(np.int64), uv, cKDTree(pts), col, nrm, a.tex, hi)
    buf = io.BytesIO()
    Image.fromarray((img.clip(0, 1) * 255).astype(np.uint8)).save(buf, "JPEG", quality=88)

    baked = ROOT / "assets/raw" / f"{name}.baked.glb"
    write_glb(baked, Pn, vertex_normals(Pn, Fn.astype(np.int64)), uv, Fn, buf.getvalue())
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npx", "--no-install", "gltfpack", "-i", str(baked), "-o", str(dst.resolve()), "-cc", "-kn"],
                   check=True, cwd=ROOT, capture_output=True)

    prev = ROOT / "assets/ref/previews" / f"{name}.png"
    prev.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(Path(__file__).parent / "render_preview.py"), str(baked), str(prev),
                    "--size", "320", "--title", name], check=True)
    print(f"[optimize] {src.name}: {len(F):,} -> {len(Fn):,} triangles, {a.tex}px baked, "
          f"{src.stat().st_size // 1024:,} KB -> {dst.stat().st_size // 1024:,} KB, preview {prev.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
