"""Leaves, grime and posters from the user's sheets: white background -> alpha. Writes leaf.png (2 sprays) and decals.png (8 x 8 cells)."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage as nd
R = Path(__file__).resolve().parents[2]; U = R / "assets/staging/hero/user"; OUT = R / "assets/staging/hero/tex"
A, B = (np.asarray(Image.open(U / f"cutouts{k}.png").convert("RGBA"), np.float32) / 255 for k in (0, 1))
SA, SB = (1500, 500), (1126, 845)
def crop(img, S, x0, y0, x1, y1):
    h, w = img.shape[:2]; return img[int(y0 / S[1] * h):int(y1 / S[1] * h), int(x0 / S[0] * w):int(x1 / S[0] * w)]
def hard(c, tol=.12):
    if c[..., 3].min() < .5: return np.clip(c[..., 3], 0, 1)
    c = c[..., :3]
    bg = (c.min(-1) > 1 - tol) & (c.max(-1) - c.min(-1) < .05); lab, n = nd.label(bg); edge = set(lab[0]) | set(lab[-1]) | set(lab[:, 0]) | set(lab[:, -1]); edge.discard(0)
    out = np.isin(lab, list(edge)); sz = nd.sum(bg, lab, range(1, n + 1)) if n else []
    for i, s in enumerate(sz, 1):
        if s > 25 and c[lab == i].mean() > .95: out |= lab == i
    return nd.gaussian_filter(1 - nd.binary_dilation(out).astype(np.float32), .7)
def soft(c):
    if c[..., 3].min() < .5: return np.clip(c[..., 3], 0, 1), c[..., :3]
    c = c[..., :3]
    L = c.min(-1); a = np.clip((.93 - L) / .45, 0, 1); col = np.where(a[..., None] > .03, (c - (1 - a[..., None])) / np.maximum(a[..., None], .03), c); return a, np.clip(col, 0, 1)
def bleed(c, a):
    c = c[..., :3]
    m = a > .6; i = nd.distance_transform_edt(~m, return_distances=False, return_indices=True); return np.where(m[..., None], c, c[i[0], i[1]])
def fit(c, a, size, stretch):
    lab, n = nd.label(a > .15); sz = np.array(nd.sum(a > .15, lab, range(1, n + 1))); keep = np.isin(lab, 1 + np.where(sz > max(12, .004 * sz.max()))[0]); a = a * nd.binary_dilation(keep, iterations=3); ys, xs = np.where(a > .15)
    c, a = c[ys.min():ys.max() + 1, xs.min():xs.max() + 1], a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; asp = c.shape[1] / c.shape[0]
    s = (size, size) if stretch else ((size, int(size / asp)) if asp > 1 else (int(size * asp), size))
    im = np.dstack([np.asarray(Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).resize(s, Image.LANCZOS)), np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize(s, Image.LANCZOS))])
    o = np.zeros((size, size, 4), np.uint8); o[..., :3] = (c.mean((0, 1)) * 255).astype(np.uint8); x, y = (size - s[0]) // 2, (size - s[1]) // 2; o[y:y + s[1], x:x + s[0]] = im; return o, asp
leaf = np.zeros((1024, 2048, 4), np.uint8)
for k, c in enumerate((crop(A, SA, 0, 0, 493, 500), crop(B, SB, 5, 0, 474, 835))):
    a = hard(c, .16); d = bleed(c, a); leaf[:, k * 1024:(k + 1) * 1024] = fit(d, a, 1024, True)[0]
Image.fromarray(leaf, "RGBA").save(OUT / "leaf.png")
xa, ya, xp, yp = [497, 622, 746, 870, 1003], [0, 172, 326, 500], [1010, 1136, 1250, 1375, 1500], [10, 168, 327, 492]
xb, yb = [485, 646, 803, 960, 1126], [0, 143, 258, 386, 536, 681, 845]
ca, pa, cb = (lambda x, y: crop(A, SA, xa[x], ya[y], xa[x + 1], ya[y + 1])), (lambda x, y: crop(A, SA, xp[x], yp[y], xp[x + 1], yp[y + 1])), (lambda x, y: crop(B, SB, xb[x], yb[y], xb[x + 1], yb[y + 1]))
grime = [ca(0, 0), ca(1, 0), ca(2, 0), ca(3, 1), ca(0, 2), ca(1, 2), ca(3, 2), cb(0, 0), cb(1, 0), cb(2, 0), cb(0, 2), cb(1, 2), cb(3, 2)]
patch = [ca(3, 0), ca(0, 1), ca(1, 1), ca(2, 1), ca(2, 2), cb(3, 0), cb(0, 1), cb(1, 1), cb(2, 1), cb(2, 2)]
# pictures of mosques, shrines and religious-style calligraphy are left out: they should not appear torn on dirty walls
post = [pa(x, y) for y in range(3) for x in range(4) if (x, y) not in ((0, 0), (0, 1), (3, 1))] + [cb(x, y) for y in (3, 4, 5) for x in range(4) if (x, y) not in ((2, 3), (0, 5), (2, 5))]
at = np.zeros((2048, 2048, 4), np.uint8); meta = []
for i, (k, c) in enumerate([("g", c) for c in grime] + [("p", c) for c in patch] + [("o", c) for c in post]):
    if k == "g": a, d = soft(c); d = bleed(d, np.where(a > .3, 1, 0))
    else: a = hard(c); d = bleed(c, a)
    cell, asp = fit(d, a, 244, True); y, x = i // 8 * 256 + 6, i % 8 * 256 + 6; at[y:y + 244, x:x + 244] = cell; meta.append((k, round(float(asp), 2)))
Image.fromarray(at, "RGBA").save(OUT / "decals.png"); print("DECALS =", meta)
bg = Image.new("RGB", (2048, 2048), (150, 120, 110)); bg.paste(Image.fromarray(at, "RGBA"), mask=Image.fromarray(at[..., 3])); lf = Image.new("RGB", (2048, 1024), (150, 160, 190)); lf.paste(Image.fromarray(leaf, "RGBA"), mask=Image.fromarray(leaf[..., 3]))
o = Image.new("RGB", (1400, 900)); o.paste(bg.resize((900, 900)), (0, 0)); o.paste(lf.resize((500, 250)), (900, 0)); o.save("/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/e00ee601-c8e4-42ac-ad9d-12044b8995d9/scratchpad/cut.jpg")
