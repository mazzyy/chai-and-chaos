"""Turn the user's generated images (assets/staging/hero/user) into tileable game sets: <name>_c.jpg, _n.jpg, _m.png."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
R = Path(__file__).resolve().parents[2]; U = R / "assets/staging/hero/user"; OUT = R / "assets/staging/hero/tex"
NAMES = {2: "shop_0_grocery", 3: "shop_1_cloth", 4: "shop_2_pharmacy", 5: "shop_4_electronics", 6: "shop_4_electronics_b", 7: "shop_6_food", 8: "shop_7_shoes", 1: "shop_sheet", 9: "wall_pink", 10: "wall_teal", 11: "wall_ochre",
         12: "wall_cream", 13: "wall_concrete", 14: "wall_gizri", 15: "wall_base", 16: "shutter_grey", 18: "shutter_painted", 19: "wood_shutter", 20: "bamboo", 21: "awning"}
for i, n in NAMES.items():
    p = U / f"_raw{i:02d}.png"
    if p.exists(): p.replace(U / f"{n}.png")
for p in U.glob("_raw*.png"): p.unlink()
def load(n): return np.asarray(Image.open(U / f"{n}.png").convert("RGB"), np.float32) / 255
def blur(a, s):
    h, w = a.shape[:2]; k = (np.fft.fftfreq(h)[:, None] ** 2 + np.fft.rfftfreq(w)[None] ** 2) * (2 * np.pi * s) ** 2 / 2; e = np.exp(-k)
    f = lambda x: np.fft.irfft2(np.fft.rfft2(x) * e, (h, w)).astype(np.float32)
    return f(a) if a.ndim == 2 else np.dstack([f(a[..., i]) for i in range(3)])
def seam(a, b, ax):
    """cross-fade the last b rows / columns into the first b so the result tiles"""
    a = np.moveaxis(a, ax, 0); n = len(a); t = np.linspace(0, 1, b)[:, None, None]; t = t * t * (3 - 2 * t); o = a[:n - b].copy(); o[:b] = a[:b] * t + a[n - b:] * (1 - t); return np.moveaxis(o, 0, ax)
def period(a, lo, hi):
    p = a.mean((1, 2)); p = p - p.mean(); c = [np.corrcoef(p[:-k], p[k:])[0, 1] for k in range(lo, hi)]; return lo + int(np.argmax(c))
def rows(a, n_lo, n_hi):
    """crop to a whole number of slats"""
    k = period(a, len(a) // n_hi, len(a) // n_lo); m = len(a) // k; best, bj = 9, 0
    for e in range((m - 1) * k - 6, min(len(a), m * k + 6)):
        if e + 1 >= len(a): break
        d = np.abs(a[e] - a[0]).mean() + np.abs(a[e - 1] - a[1]).mean() * .0
        if d < best: best, bj = d, e
    return a[:bj], k
def even(a, s, k):
    """remove slow brightness / colour drift"""
    L = blur(a, s); return np.clip(a * (1 + k * (L.mean((0, 1)) / np.maximum(L, .05) - 1)), 0, 1)
def out(name, a, size=2048, bump=2.2, rough=(.9, -.25), paint=None, gain=1.0):
    im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((size, size), Image.LANCZOS); a = np.asarray(im, np.float32) / 255
    if paint is None: paint = np.ones(a.shape[:2], np.float32)
    else: paint = np.asarray(Image.fromarray((paint * 255).astype(np.uint8)).resize((size, size), Image.BILINEAR), np.float32) / 255
    g = a @ np.array([.3, .59, .11], np.float32); h = (g - blur(g, 40)) * .6 + (g - blur(g, 6)) * .8
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * bump * 3; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * bump * 3
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    cav = np.clip((blur(g, 14) - g) * 3, 0, 1); ro = np.clip(rough[0] + rough[1] * (g - g.mean()), .2, 1)
    Image.fromarray((np.clip(a * gain, 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_c.jpg", quality=94)
    Image.fromarray(((n * .5 + .5) * 255).astype(np.uint8)).save(OUT / f"{name}_n.jpg", quality=95)
    Image.fromarray((np.clip(np.dstack([ro, paint, cav]), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_m.png"); print(name, (a.mean((0, 1)) * 255).round())
def wall(src, b=150, k=.45): a = load(src); return seam(seam(even(a, 170, k), b, 0), b, 1)
def neutral(a):
    """divide the paint colour out so any tint works; mask = where the paint is"""
    med = np.median(a.reshape(-1, 3), 0); ch = lambda x: x / np.maximum(x.sum(-1, keepdims=True), .05)
    d = np.linalg.norm(ch(a) - ch(med), axis=-1); m = 1 - np.clip((blur(d, 1.5) - .05) / .05, 0, 1)
    w = np.clip(a / med * .86, 0, 1); g = w.mean(-1, keepdims=True); w = g + (w - g) * .15
    return a * (1 - m[..., None]) + w * m[..., None], m
def vseam(a): return seam(a, 150, 1)
for n, s in (("wpink", "wall_pink"), ("wteal", "wall_teal"), ("wochre", "wall_ochre"), ("wcream", "wall_cream")):
    w_ = wall(s)
    if n == "wochre": w_ = w_ * .72 + w_.mean(-1, keepdims=True) * .28
    out(n, w_)
c = wall("wall_concrete"); out("wconc", c); out("concrete", np.clip(c * 1.35, 0, 1), paint=np.full(c.shape[:2], .7, np.float32))
p, m = neutral(wall("wall_pink")); out("plaster", p, paint=m); p, m = neutral(wall("wall_ochre")); out("plasterold", p, paint=m)
g = even(load("wall_gizri"), 220, .3); e = [np.abs(g[0] - g[-1]).mean(), np.abs(g[:, 0] - g[:, -1]).mean()]; print("gizri edges", e); out("stone", g, bump=3, paint=np.full(g.shape[:2], .5, np.float32))
b = load("wall_base")[40:-18, 60:-60]; out("wbase", seam(b, 160, 1), paint=np.zeros(b.shape[:2], np.float32)[:, :b.shape[1] - 160])
for n, s, lo, hi in (("shutter", "shutter_grey", 13, 19), ("shutterp", "shutter_painted", 11, 16)):
    a, k = rows(load(s), lo, hi); print(s, a.shape, "slat", k); a = vseam(a); out(n, a, bump=2.6, rough=(.6, -.3), paint=np.full(a.shape[:2], .8 if n == "shutter" else 0, np.float32), gain=1.25 if n == "shutter" else 1.0)
a, k = rows(load("wood_shutter"), 9, 13); print("louvre", a.shape, k); out("louvre", a, bump=2.6, paint=np.full(a.shape[:2], .3, np.float32), gain=1.1)
out("bamboo", seam(seam(load("bamboo"), 60, 0), 120, 1), bump=2.4, paint=np.full((10, 10), .5, np.float32)); out("awning", seam(load("awning")[:, 190:], 60, 0), bump=2, rough=(.95, 0))
A = np.zeros((4096, 4096, 3), np.uint8); sheet = load("shop_sheet"); H, W = sheet.shape[:2]
cell = lambda x, y: sheet[int(H * y / 2) + 6:int(H * (y + 1) / 2) - 6, int(W * x / 4) + 8:int(W * (x + 1) / 4) - 8]
src = [load("shop_0_grocery"), load("shop_1_cloth"), load("shop_2_pharmacy"), cell(3, 0), load("shop_4_electronics"), load("shop_4_electronics_b"), load("shop_6_food"), load("shop_7_shoes"), cell(1, 1), cell(3, 1)]
for i, s in enumerate(src): A[(i // 4) * 1024:(i // 4 + 1) * 1024, (i % 4) * 1024:(i % 4 + 1) * 1024] = np.asarray(Image.fromarray((s * 255).astype(np.uint8)).resize((1024, 1024), Image.LANCZOS))
Image.fromarray(A).save(OUT / "goods_c.jpg", quality=93); print("goods", len(src))

# ---- ground sheets: 2 x 2 cells (slabs, road / dust, roof), two versions mixed so tiles repeat less
def gc(k, x, y): a = load(f"ground_sheet{k}"); return a[[8, 636][y]:[8, 636][y] + 610, [8, 638][x]:[8, 638][x] + 610]
def mosaic(x, y, b=90):
    A, B = even(gc(0, x, y), 200, .6), even(gc(1, x, y), 200, .6); B = np.clip(B * (A.mean((0, 1)) / B.mean((0, 1))), 0, 1); C = A[::-1, ::-1]; D = B[::-1, ::-1]
    def join(p, q, ax):
        p, q = np.moveaxis(p, ax, 0), np.moveaxis(q, ax, 0); t = np.linspace(0, 1, b)[:, None, None]; t = t * t * (3 - 2 * t)
        return np.moveaxis(np.concatenate([p[:-b], p[-b:] * (1 - t) + q[:b] * t, q[b:]]), 0, ax)
    m = join(join(A, B, 1), join(D, C, 1), 0); return seam(seam(m, b, 0), b, 1)
s0 = load("ground_sheet0")[0:624, 0:624]; out("slabs", even(s0, 260, .5), bump=.9, paint=np.zeros((8, 8), np.float32), gain=1.12)
out("road", mosaic(1, 0), bump=.8, paint=np.zeros((8, 8), np.float32)); out("dust", mosaic(0, 1), bump=1, paint=np.zeros((8, 8), np.float32)); out("roof", mosaic(1, 1), bump=.6, paint=np.full((8, 8), .4, np.float32), gain=1.1)
