"""Procedural tileable 2K sets for the city houses (tools/city/house_kit.py), same layout as tools/hero/textures.py:
<name>_c.jpg colour, _n.jpg normal (DirectX), _m.png R roughness, G paint mask, B cavity. New names only (h*), so no
existing set is touched:
  htile   terracotta roof tiles (Spanish / Mediterranean villas), one tile 0.25 x 0.4 m      tile = 2 m
  hbrick  red brick pavers, herringbone, for driveways (1980s DHA, Bahria villas)             tile = 1.6 m
  hstack  stacked ledgestone cladding strips (brown / grey), house fronts and gate piers      tile = 1.2 m
  hfloor  grey + white cement tiles with a pattern, forecourts of new small houses            tile = 1.2 m
  tools/.venv/bin/python tools/city/house_textures.py"""
from pathlib import Path
import numpy as np
from PIL import Image
S = 2048
OUT = Path(__file__).resolve().parents[2] / "assets" / "staging" / "hero" / "tex"
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S
one = np.ones((S, S), np.float32)


def noise(seed, lo, hi, beta=1.6, ax=1.0, ay=1.0):
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((S, S)).astype(np.float32))
    fy = np.fft.fftfreq(S, 1 / S)[:, None] * ay; fx = np.fft.rfftfreq(S, 1 / S)[None] * ax
    k = np.hypot(fx, fy); k[0, 0] = 1
    f *= np.where((k >= lo) & (k <= hi), k ** (-beta), 0)
    n = np.fft.irfft2(f, (S, S)); a, b = np.percentile(n, (1, 99))
    return np.clip((n - a) / (b - a), 0, 1).astype(np.float32)


def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mixc(a, b, m):
    return a * (1 - m[..., None]) + b * m[..., None]


def C(*v):
    return np.array(v, np.float32) / 255


def normal(h, k):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def save(name, c, h, k, rough, paint, cav):
    Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_c.jpg", quality=93)
    Image.fromarray((np.clip(normal(h, k), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_n.jpg", quality=95)
    Image.fromarray((np.clip(np.dstack([rough, paint, cav]), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_m.png")
    print(name, (c.mean((0, 1)) * 255).round())


def tile():
    """S-tiles in rows: 8 columns x 5 rows per 2 m; rounded profile across, overlap shadow at the top of each row"""
    cols, rows = 8, 5
    u = xx * cols + 0.5 * (np.floor(yy * rows) % 2)
    fu, fv = u % 1, (yy * rows) % 1
    cid = (np.floor(u) % cols + np.floor(yy * rows) * 13) % 97
    prof = np.sin(fu * np.pi) ** .6                                     # barrel
    lap = sm(fv, 0, .12)                                                # shadow under the row above
    fine, mid = noise(51, 60, 700, .7), noise(52, 3, 40, 1.2)
    r = np.random.default_rng(5).uniform(size=97)[cid.astype(int)]
    base = mixc(C(176, 84, 52) * one[..., None], C(146, 64, 40) * one[..., None], r * .7 + mid * .3)
    base = mixc(base, C(196, 120, 80) * one[..., None], sm(r, .85, .95) * .7)     # a few pale tiles
    lichen = sm(noise(53, 2, 30, 1.3), .62, .8) * (1 - prof)
    soot = sm(noise(54, 1, 12, 1.5, 1, 3), .55, .95)
    c = base * (0.72 + .3 * prof[..., None]) * (0.55 + .45 * lap[..., None]) * (0.9 + .18 * fine[..., None])
    c = mixc(c, C(96, 92, 70) * one[..., None], lichen * .5) * (1 - .25 * soot[..., None])
    h = prof * .8 + lap * .4 + fine * .08
    save("htile", c, h, 7, .78 + .1 * (fine - .5), one * .25, np.clip((1 - lap) + (1 - prof) * .5 + soot * .3, 0, 1))


def brick():
    """basket-weave pavers: 0.2 m cells of two 0.2 x 0.1 m bricks, orientation alternating per cell; 1.6 m tile = 8 cells"""
    n = 8
    X, Y = xx * n, yy * n
    cx, cy = np.floor(X), np.floor(Y)
    fx, fy = X - cx, Y - cy
    alt = (cx + cy) % 2
    a_ = np.where(alt == 0, fx, fy)                                     # across the two bricks of the cell
    b_ = np.where(alt == 0, fy, fx)
    half = np.floor(a_ * 2)
    ga = (a_ * 2) % 1
    edge = np.minimum(np.minimum(ga, 1 - ga) / 2, np.minimum(b_, 1 - b_))
    joint = sm(edge, .012, .04)
    cid = ((cx * 7 + cy * 13 + half * 29) % 211).astype(int)
    r = np.random.default_rng(9).uniform(size=211)[cid]
    fine, mid = noise(61, 60, 800, .6), noise(62, 2, 30, 1.3)
    base = mixc(C(170, 78, 56) * one[..., None], C(136, 62, 46) * one[..., None], r)
    base = mixc(base, C(188, 108, 80) * one[..., None], sm(r, .82, .95) * .7)
    dust = sm(noise(63, 2, 40, 1.2), .5, .9)
    oil = sm(noise(64, 2, 14, 1.6), .7, .95)
    rounded = np.clip(edge * 14, 0, 1) ** .5
    c = mixc(C(150, 138, 120) * one[..., None], base * (0.84 + .2 * fine[..., None]) * (0.85 + .15 * rounded[..., None]), joint)
    c = mixc(c, C(178, 158, 130) * one[..., None], dust * .3) * (1 - .18 * oil[..., None])
    save("hbrick", c, joint * .7 + rounded * .2 + .08 * fine + .08 * mid, 6, .82 + .08 * (fine - .5), one * .15, np.clip((1 - joint) + dust * .3, 0, 1))


def stack():
    """ledgestone: horizontal strips 3-7 cm high, random lengths, protruding by random amounts"""
    rng = np.random.default_rng(17)
    h = np.zeros((S, S), np.float32); c = np.zeros((S, S, 3), np.float32); cav = np.zeros((S, S), np.float32)
    y = 0
    pal = [C(150, 118, 86), C(122, 96, 72), C(176, 150, 118), C(104, 86, 70), C(160, 138, 110), C(132, 124, 116)]
    while y < S:
        rh = int(rng.integers(50, 120))
        x = int(rng.integers(0, 200))
        while x < S + 400:
            L = int(rng.integers(160, 600))
            col = pal[int(rng.integers(0, len(pal)))] * rng.uniform(.85, 1.12)
            dep = rng.uniform(.3, 1.0)
            ys, ye = y + 4, min(S, y + rh - 4)
            xs = np.arange(x + 4, x + L - 4) % S
            if ye > ys:
                c[ys:ye][:, xs] = col
                h[ys:ye][:, xs] = dep
            x += L
        cav[y:y + 4] = 1
        y += rh
    fine, mid = noise(71, 80, 900, .5), noise(72, 6, 80, 1.1)
    gap = h < .05
    c[gap] = C(60, 52, 44)
    c = c * (0.78 + .3 * fine[..., None] + .12 * mid[..., None])
    h = h + fine * .25 + mid * .2
    save("hstack", c, h, 8, .9 + .06 * (fine - .5), one * .1, np.clip(gap * 1.0 + cav * .5, 0, 1))


def floor():
    """30 cm cement tiles: grey field with white quatrefoil-ish inlay every second tile (forecourt tiles)"""
    n = 4
    X, Y = xx * n, yy * n
    fx, fy = X % 1, Y % 1
    edge = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
    joint = sm(edge, .01, .03)
    alt = (np.floor(X) + np.floor(Y)) % 2
    d = np.abs(fx - .5) + np.abs(fy - .5)
    ring = sm(np.abs(d - .32), .05, .02)
    star = (sm(.12, .16, np.minimum(np.abs(fx - .5), np.abs(fy - .5)) * 2.0) if False else sm(np.minimum(np.abs(fx - .5), np.abs(fy - .5)), .06, .03))
    pat = np.clip(ring + star * (d < .5), 0, 1) * alt
    fine = noise(81, 80, 900, .5)
    stain = sm(noise(82, 2, 30, 1.3), .55, .9)
    base = mixc(C(150, 150, 148) * one[..., None], C(226, 224, 218) * one[..., None], pat)
    c = mixc(C(96, 94, 90) * one[..., None], base * (0.9 + .14 * fine[..., None]), joint)
    c = c * (1 - .1 * stain[..., None])
    save("hfloor", c, joint * .6 + fine * .05, 4, .7 + .1 * (fine - .5), one * .1, np.clip((1 - joint) + stain * .3, 0, 1))


if __name__ == "__main__":
    tile(); brick(); stack(); floor()
