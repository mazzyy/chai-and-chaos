"""The owner's Clifton/DHA images (assets/staging/hero/user/clifton/src) -> tileable game sets in assets/staging/hero/tex:
cwhite, cwhite2, ccream (one storey tall), cgrey, cslab, cwood, cjaali, verge (+ _c.jpg/_n.jpg/_m.png) and the leaf sheets
bougain.png / conoc.png (two sprays each, same layout as leaf.png). Pattern textures are cut at their joints, not blended."""
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]; U = R / "assets/staging/hero/user/clifton/src"; OUT = R / "assets/staging/hero/tex"


def load(n): return np.asarray(Image.open(U / n).convert("RGB"), np.float32) / 255
def blur(a, s):
    h, w = a.shape[:2]; k = (np.fft.fftfreq(h)[:, None] ** 2 + np.fft.rfftfreq(w)[None] ** 2) * (2 * np.pi * s) ** 2 / 2; e = np.exp(-k)
    f = lambda x: np.fft.irfft2(np.fft.rfft2(x) * e, (h, w)).astype(np.float32)
    return f(a) if a.ndim == 2 else np.dstack([f(a[..., i]) for i in range(3)])
def seam(a, b, ax):
    a = np.moveaxis(a, ax, 0); n = len(a); t = np.linspace(0, 1, b)[:, None, None]; t = t * t * (3 - 2 * t); o = a[:n - b].copy(); o[:b] = a[:b] * t + a[n - b:] * (1 - t); return np.moveaxis(o, 0, ax)
def even(a, s, k): L = blur(a, s); return np.clip(a * (1 + k * (L.mean((0, 1)) / np.maximum(L, .05) - 1)), 0, 1)
def out(name, a, size=2048, bump=2.2, rough=(.9, -.25), paint=0.0, gain=1.0):
    H = size if a.shape[0] >= a.shape[1] * .9 else int(size * a.shape[0] / a.shape[1])
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS); a = np.asarray(im, np.float32) / 255
    g = a @ np.array([.3, .59, .11], np.float32); h = (g - blur(g, 40)) * .6 + (g - blur(g, 6)) * .8
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * bump * 3; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * bump * 3
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    cav = np.clip((blur(g, 14) - g) * 3, 0, 1); ro = np.clip(rough[0] + rough[1] * (g - g.mean()), .2, 1)
    Image.fromarray((np.clip(a * gain, 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_c.jpg", quality=94)
    Image.fromarray(((n * .5 + .5) * 255).astype(np.uint8)).save(OUT / f"{name}_n.jpg", quality=95)
    Image.fromarray((np.clip(np.dstack([ro, np.full_like(ro, paint), cav]), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_m.png"); print(name, (a.mean((0, 1)) * 255).round())
def wall(a, b=110, k=.45): return seam(seam(even(a, 170, k), b, 0), b, 1)
def joints(p, n):
    """positions of the n darkest, evenly spread lines in profile p (the joints)"""
    p = blur(p[None, :] - p.mean(), 2)[0] if False else p - np.convolve(p, np.ones(41) / 41, "same")
    L = len(p); best = None
    for step in range(int(L / (n + 1.2)), int(L / (n - .2))):
        for o in range(0, step):
            idx = [o + k * step for k in range(n + 1) if o + k * step < L]
            if len(idx) < n: continue
            s = sum(min(p[max(i - 2, 0):i + 3]) for i in idx)
            if best is None or s < best[0]: best = (s, o, step)
    return best[1], best[2]


S4 = load("Limestone, Wood, and Floral Breeze Blocks-4.png"); h, w = S4.shape[:2]
# limestone 3 x 3: crop exactly between two joint lines each way (2 x 2 panels, the joint on the left/top edge only)
st = S4[:h // 2, :w // 2]; g = st.mean(-1)
ox, sx = joints(g.mean(0), 3); oy, sy = joints(g.mean(1), 3); print("slab joints", ox, sx, oy, sy)
x0, y0 = ox, oy
sl = st[y0:y0 + 2 * sy, x0:x0 + 2 * sx] if y0 + 2 * sy <= st.shape[0] and x0 + 2 * sx <= st.shape[1] else st[y0:y0 + sy, x0:x0 + sx]
out("cslab", even(sl, 200, .4), bump=1.4, rough=(.55, -.2), paint=.2)
# wood strips: cut at a gap so the strips repeat whole
wd = S4[:h // 2, w // 2:]; gx_ = wd.mean(-1).mean(0); o, s = joints(gx_, 10); n = (wd.shape[1] - o) // s
wd = wd[:, o:o + n * s]; out("cwood", seam(even(wd, 200, .3), 60, 0), bump=2.0, rough=(.7, -.2), paint=0)
# jaali: the block of 4 x 4 screen blocks on white, cropped to its edges
jb = S4[h // 2:, :]; m = jb.min(-1) < .85; ys, xs = np.where(m); jb = jb[ys.min() + 2:ys.max() - 1, xs.min() + 2:xs.max() - 1]
out("cjaali", jb, bump=3.0, rough=(.85, -.2), paint=.6)
out("cwhite", wall(load("Weathered White Stucco Texture-5.png")), bump=2.4, paint=.9)
out("cwhite2", wall(load("Weathered White Stucco Texture-1.png")), bump=2.4, paint=.9)
out("cgrey", wall(load("cl_paint_grey.png"), 70), bump=2.6, paint=.9)
cr = load("cl_plaster_cream_old.png"); out("ccream", seam(even(cr, 200, .15), 70, 1), bump=2.4, paint=.3)    # one storey: streaks at the top, damp at the foot
out("verge", wall(load("Gritty Sandy Roadside Texture.png"), 120, .5), bump=1.2, paint=0)
for n, f in (("bougain", "Bougainvillea Sprays Cutout.png"), ("conoc", "Conocarpus Foliage Branch Cutouts.png")):
    im = Image.open(U / f).convert("RGBA"); a = np.asarray(im, np.float32) / 255
    al = a[..., 3]; c = a[..., :3]                     # bleed colour into the transparent part (no dark fringes)
    from scipy import ndimage as nd
    i = nd.distance_transform_edt(al < .5, return_distances=False, return_indices=True); c = np.where((al > .5)[..., None], c, c[i[0], i[1]])
    o_ = np.dstack([c, al]); Image.fromarray((o_ * 255).astype(np.uint8), "RGBA").resize((2048, 1024), Image.LANCZOS).save(OUT / f"{n}.png"); print(n, im.size)
# white marble for the monuments: the owner's limestone slabs, colour taken out, veins kept
sl2 = np.asarray(Image.open(OUT / "cslab_c.jpg"), np.float32) / 255
g_ = sl2.mean(-1, keepdims=True); mar = np.clip(g_ + (sl2 - g_) * .18, 0, 1); mar = np.clip((mar - mar.mean()) * 1.6 + .86, 0, 1) * np.array([1.0, .99, .97])
out("cmarble", mar, bump=1.2, rough=(.35, -.1), paint=.85)
