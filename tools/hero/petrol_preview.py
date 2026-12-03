"""CPU preview of the petrol stations (no Blender / Unreal, safe beside other jobs): vertex colours + the brand atlas,
sun shading, two views per station.   tools/.venv/bin/python tools/hero/petrol_preview.py [n ...]"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/hero"))
import kit as K  # noqa: E402
import petrol_station as PS  # noqa: E402

ATL = np.asarray(Image.open(ROOT / "assets/staging/hero/tex/petrol_c.jpg").convert("RGB"), np.float32) / 255
TINT = {"tubelight": (1.6, 1.6, 1.55), "glass": (.10, .13, .16), "rubber": (.03, .03, .03)}


def tris(m):
    out = []
    for store, k in ((m.q, 4), (m.t, 3)):
        for mat, items in store.items():
            for p, n, uv, col, a, seed in items:
                p = np.asarray(p); uv = np.asarray(uv, float)
                for idx in ([0, 1, 2], [0, 2, 3]) if k == 4 else ([0, 1, 2],):
                    out.append((mat, p[idx], uv[idx], np.asarray(col[:3], float)))
    return out


def render(T, eye, target, fov, W=960, H=600):
    f = np.asarray(target, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    img = np.ones((H, W, 3)) * np.linspace(1, .8, H)[:, None, None] * np.array([.62, .76, .92])
    zb = np.full((H, W), np.inf)
    fl = (W / 2) / math.tan(math.radians(fov) / 2)
    sun = np.array([.45, .8, .35]); sun /= np.linalg.norm(sun)
    # ground
    T = T + [("ground", np.array([[x0, 0, z0], [x0 + 400, 0, z0], [x0 + 400, 0, z0 + 400]]), np.zeros((3, 2)), np.array([.36, .34, .31]))
             for x0, z0 in [(eye[0] - 200, eye[2] - 200)]] + \
        [("ground", np.array([[eye[0] - 200, 0, eye[2] - 200], [eye[0] + 200, 0, eye[2] + 200], [eye[0] - 200, 0, eye[2] + 200]]), np.zeros((3, 2)), np.array([.36, .34, .31]))]
    for mat, p, uv, col in T:
        q = p - eye
        cz = q @ f
        if (cz < .3).any():
            continue
        sx = W / 2 + (q @ r) / cz * fl; sy = H / 2 - (q @ u) / cz * fl
        x0, x1 = int(max(sx.min(), 0)), int(min(sx.max() + 1, W)); y0, y1 = int(max(sy.min(), 0)), int(min(sy.max() + 1, H))
        if x0 >= x1 or y0 >= y1:
            continue
        d = (sy[1] - sy[2]) * (sx[0] - sx[2]) + (sx[2] - sx[1]) * (sy[0] - sy[2])
        if abs(d) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
        w0 = ((sy[1] - sy[2]) * (gx - sx[2]) + (sx[2] - sx[1]) * (gy - sy[2])) / d
        w1 = ((sy[2] - sy[0]) * (gx - sx[2]) + (sx[0] - sx[2]) * (gy - sy[2])) / d
        w2 = 1 - w0 - w1
        ins = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
        iz = w0 / cz[0] + w1 / cz[1] + w2 / cz[2]
        z = 1 / np.maximum(iz, 1e-9)
        sub = zb[y0:y1, x0:x1]
        hit = ins & (z < sub)
        if not hit.any():
            continue
        n = np.cross(p[1] - p[0], p[2] - p[0]); n /= np.linalg.norm(n) + 1e-12
        if n @ (eye - p[0]) < 0:
            n = -n
        sh = .45 + .55 * max(0.0, float(n @ sun))
        if mat == "petrol":
            uu = (w0 * uv[0, 0] / cz[0] + w1 * uv[1, 0] / cz[1] + w2 * uv[2, 0] / cz[2]) * z
            vv = (w0 * uv[0, 1] / cz[0] + w1 * uv[1, 1] / cz[1] + w2 * uv[2, 1] / cz[2]) * z
            c = ATL[np.clip((vv * 2048).astype(int), 0, 2047), np.clip((uu * 2048).astype(int), 0, 2047)] * (.75 + .25 * sh)
        else:
            base = np.array(TINT.get(mat, col)) if mat in TINT else col ** (1 / 2.2)
            c = np.broadcast_to(np.clip(base * (1 if mat == "tubelight" else sh), 0, 1), gx.shape + (3,))
        sub[hit] = z[hit]
        img[y0:y1, x0:x1][hit] = c[hit]
    return (np.clip(img, 0, 1) * 255).astype(np.uint8)


def main():
    P = PS.usable(PS.plots())
    O = np.round(np.mean([[p["poly"].centroid.x, p["poly"].centroid.y] for p in P], 0))
    pick = [int(a) for a in sys.argv[1:]] or list(range(len(P)))
    font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 22)
    rows = []
    for k in pick:
        m = K.Mesh(); info = PS.station(m, P[k], O, k); T = tris(m)
        p = P[k]; c = p["poly"].centroid
        from shapely.ops import nearest_points
        pr = nearest_points(p["road"], c)[0]
        v = np.array([pr.x - c.x, pr.y - c.y]); v /= np.linalg.norm(v) + 1e-9; sd = np.array([-v[1], v[0]])
        cx, cz = c.x - O[0], c.y - O[1]
        a = render(T, np.array([cx + v[0] * 24 + sd[0] * 12, 1.7, cz + v[1] * 24 + sd[1] * 12]), (cx, 3.0, cz), 70)
        b = render(T, np.array([cx + v[0] * 30 + sd[0] * 22, 24, cz + v[1] * 30 + sd[1] * 22]), (cx, 1.0, cz), 55)
        row = Image.new("RGB", (1920, 640), (30, 30, 30)); row.paste(Image.fromarray(a), (0, 40)); row.paste(Image.fromarray(b), (960, 40))
        ImageDraw.Draw(row).text((10, 8), f"PS_{k:02d}  {p['district']}  {info['brand']}{' CNG' if p['cng'] else ''}   (left: from the street, right: from above)", fill=(240, 240, 240), font=font)
        rows.append(row)
    sheet = Image.new("RGB", (1920, 640 * len(rows)))
    for i, r_ in enumerate(rows):
        sheet.paste(r_, (0, 640 * i))
    out = ROOT / "assets/ref/previews/petrol_stations.jpg"
    sheet.save(out, quality=86)
    print("->", out)


if __name__ == "__main__":
    main()
