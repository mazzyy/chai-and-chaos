"""Project the owner's front image onto the front of a TRELLIS prop (sharp glass fronts: fridge bottles, phones, biscuits).

TRELLIS can't see through glass, so glass-front props come out muddy or empty. The source image *is* the front view,
so every texel that faces the front (+Z, the preview's "front") and is visible from it takes its colour straight from
the image. The cut-out's alpha box is matched to the model's front silhouette box. CPU only, small: safe beside TRELLIS.

  tools/.venv/bin/python tools/props/front_project.py sp-drinks-fridge [--back] [--pitch 0.45] [--min-facing 0.35]
reads  assets/raw/<id>.baked.glb + assets/staging/shops/<id>_cut.png
writes assets/raw/<id>.baked.glb (original kept as <id>.trellis.glb), assets/staging/shops/3d/<id>.glb, preview
"""
import argparse
import io
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import render_preview  # noqa: E402
from optimize import vertex_normals, write_glb  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def bary(xs, ys, x0, x1, y0, y1):
    d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
    if abs(d) < 1e-12:
        return None
    gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
    w0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
    w1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
    return w0, w1, 1 - w0 - w1


def front_depth(P, F, lo, hi, R):
    """Orthographic depth (max z) seen from +Z, R x R over the x/y box."""
    sx = (P[:, 0] - lo[0]) / (hi[0] - lo[0]) * R
    sy = (hi[1] - P[:, 1]) / (hi[1] - lo[1]) * R
    zb = np.full((R, R), -np.inf)
    for a, b, c in F:
        xs, ys = sx[[a, b, c]], sy[[a, b, c]]
        x0, x1 = int(max(xs.min(), 0)), int(min(xs.max() + 1, R))
        y0, y1 = int(max(ys.min(), 0)), int(min(ys.max() + 1, R))
        if x0 >= x1 or y0 >= y1:
            continue
        w = bary(xs, ys, x0, x1, y0, y1)
        if w is None:
            continue
        inside = (w[0] >= -1e-6) & (w[1] >= -1e-6) & (w[2] >= -1e-6)
        zz = w[0] * P[a, 2] + w[1] * P[b, 2] + w[2] * P[c, 2]
        sub = zb[y0:y1, x0:x1]
        m = inside & (zz > sub)
        sub[m] = zz[m]
    return zb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("--back", action="store_true",
                    help="TRELLIS built the front facing -Z: turn the model 180 degrees first (saved turned, front = +Z)")
    ap.add_argument("--pitch", type=float, default=0.0,
                    help="the photo looks down this many radians (sacks seen from above): project along that view")
    ap.add_argument("--min-facing", type=float, default=0.35, help="blend starts where the face normal's z exceeds this")
    a = ap.parse_args()
    raw = ROOT / "assets/raw"
    baked, keep = raw / f"{a.id}.baked.glb", raw / f"{a.id}.trellis.glb"
    if not keep.exists():
        shutil.copy(baked, keep)                       # always project onto TRELLIS's own bake, never twice
    P, U, F, tex = render_preview.load(keep)
    if a.back:
        P = P * np.array([-1.0, 1.0, -1.0])               # 180 degrees about the vertical axis (keeps the winding)
    Pw = P                                                 # what is written; P below is the camera's view of it
    cp, sp = np.cos(a.pitch), np.sin(a.pitch)
    P = P @ np.array([[1, 0, 0], [0, cp, sp], [0, -sp, cp]]).T   # same tilt as render_preview: +Z now points at the camera
    tex = tex.astype(np.float64)
    if tex.max() > 1.5:
        tex /= 255.0
    th, tw = tex.shape[:2]

    src = np.asarray(Image.open(ROOT / f"assets/staging/shops/{a.id}_cut.png").convert("RGBA")).astype(np.float64) / 255
    ih, iw = src.shape[:2]
    ys_, xs_ = np.nonzero(src[:, :, 3] > 0.5)
    bx0, bx1, by0, by1 = xs_.min(), xs_.max() + 1, ys_.min(), ys_.max() + 1

    R = 768
    lo, hi = P.min(0), P.max(0)
    zb = front_depth(P, F, lo, hi, R)
    # match the cut-out box to the model's *visible* front silhouette box
    vy, vx = np.nonzero(np.isfinite(zb))
    sl = (lo[0] + vx.min() / R * (hi[0] - lo[0]), lo[0] + (vx.max() + 1) / R * (hi[0] - lo[0]),
          hi[1] - (vy.max() + 1) / R * (hi[1] - lo[1]), hi[1] - vy.min() / R * (hi[1] - lo[1]))
    tol = 0.025 * (hi[2] - lo[2]) + 0.004

    out = tex.copy()
    hits = 0
    for f in F:
        p = P[f]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n /= np.linalg.norm(n) + 1e-12
        wf = np.clip((n[2] - a.min_facing) / 0.3, 0, 1)
        if wf <= 0:
            continue
        uv = U[f]
        xs, ys = uv[:, 0] * tw, uv[:, 1] * th
        x0, x1 = int(max(xs.min() - 1, 0)), int(min(xs.max() + 2, tw))   # +1 texel: cover chart edges
        y0, y1 = int(max(ys.min() - 1, 0)), int(min(ys.max() + 2, th))
        if x0 >= x1 or y0 >= y1:
            continue
        w = bary(xs, ys, x0, x1, y0, y1)
        if w is None:
            continue
        inside = (w[0] >= -0.02) & (w[1] >= -0.02) & (w[2] >= -0.02)
        if not inside.any():
            continue
        q = w[0][..., None] * p[0] + w[1][..., None] * p[1] + w[2][..., None] * p[2]
        dx = np.clip(((q[..., 0] - lo[0]) / (hi[0] - lo[0]) * R).astype(int), 0, R - 1)
        dy = np.clip(((hi[1] - q[..., 1]) / (hi[1] - lo[1]) * R).astype(int), 0, R - 1)
        vis = inside & (q[..., 2] >= zb[dy, dx] - tol)
        if not vis.any():
            continue
        fx = bx0 + (q[..., 0] - sl[0]) / (sl[1] - sl[0]) * (bx1 - bx0)
        fy = by0 + (sl[3] - q[..., 1]) / (sl[3] - sl[2]) * (by1 - by0)
        ix, iy = np.clip(fx.astype(int), 0, iw - 1), np.clip(fy.astype(int), 0, ih - 1)
        s = src[iy, ix]
        m = vis & (s[..., 3] > 0.5)
        wt = (wf * s[..., 3])[..., None]
        reg = out[y0:y1, x0:x1]
        reg[m] = (reg * (1 - wt) + s[..., :3] * wt)[m]
        hits += int(m.sum())

    buf = io.BytesIO()
    Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)).save(buf, "JPEG", quality=90)
    write_glb(baked, Pw, vertex_normals(Pw, F.astype(np.int64)), U, F, buf.getvalue())
    dst = ROOT / f"assets/staging/shops/3d/{a.id}.glb"
    subprocess.run(["npx", "--no-install", "gltfpack", "-i", str(baked), "-o", str(dst), "-cc", "-kn"],
                   check=True, cwd=ROOT, capture_output=True)
    prev = ROOT / "assets/ref/previews" / f"{a.id}.png"
    subprocess.run([sys.executable, str(Path(__file__).parent / "render_preview.py"), str(baked), str(prev),
                    "--size", "320", "--title", f"{a.id} (front image projected)"], check=True)
    print(f"[front] {a.id}: {hits:,} texels from the image -> {dst.relative_to(ROOT)}, preview {prev.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
