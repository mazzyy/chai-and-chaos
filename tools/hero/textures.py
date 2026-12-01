"""Tileable 2K materials for hero streets (procedural, CC0). Each set: <name>_c.jpg colour, _n.jpg normal (OpenGL->Unreal
flipped to DirectX), _m.png R = roughness, G = paint mask (where the vertex-colour tint applies), B = cavity / dirt.
Replace any file with a photo texture of the same name later; the generator and materials do not change."""
import sys
from pathlib import Path
import numpy as np
from PIL import Image
S = 2048
OUT = Path(__file__).resolve().parents[2] / "assets" / "staging" / "hero" / "tex"
OUT.mkdir(parents=True, exist_ok=True)

def noise(seed, lo, hi, beta=1.6, ax=1.0, ay=1.0):
    """tileable band-limited 1/f noise in 0..1 (normalised by percentile). lo/hi = cycles per tile; ax, ay stretch."""
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((S, S)).astype(np.float32))
    fy = np.fft.fftfreq(S, 1 / S)[:, None] * ay; fx = np.fft.rfftfreq(S, 1 / S)[None] * ax
    k = np.hypot(fx, fy); k[0, 0] = 1
    f *= np.where((k >= lo) & (k <= hi), k ** (-beta), 0)
    n = np.fft.irfft2(f, (S, S)); a, b = np.percentile(n, (1, 99))
    return np.clip((n - a) / (b - a), 0, 1).astype(np.float32)

def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def blur(h, r):
    k = np.fft.rfftfreq(S, 1 / S)[None] ** 2 + np.fft.fftfreq(S, 1 / S)[:, None] ** 2
    return np.fft.irfft2(np.fft.rfft2(h) * np.exp(-k * (r / S) ** 2 * 20), (S, S)).astype(np.float32)
def mixc(a, b, m): return a * (1 - m[..., None]) + b * m[..., None]
def C(*v): return np.array(v, np.float32) / 255
def normal(h, k):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)     # +Y down = DirectX
    return n * 0.5 + 0.5
USER = {"plaster", "plasterold", "stone", "concrete", "shutter", "slabs", "road", "goods"}      # now made from the user's images (user_textures.py)
def save(name, c, h, k, rough, paint, cav):
    if name in USER and "--all" not in sys.argv: return
    Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_c.jpg", quality=93)
    Image.fromarray((np.clip(normal(h, k), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_n.jpg", quality=95)
    Image.fromarray((np.clip(np.dstack([rough, paint, cav]), 0, 1) * 255).astype(np.uint8)).save(OUT / f"{name}_m.png")
    print(name)
one = np.ones((S, S), np.float32)
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S

def plaster(name, seed, peel):
    big = noise(seed, 1, 10, 1.4); mid = noise(seed + 1, 6, 60, 1.3); fine = noise(seed + 2, 60, 700, 0.6)
    edge = big * 0.55 + mid * 0.27 + noise(seed + 8, 40, 400, 1.0) * 0.18
    p = sm(edge, peel, peel + 0.015)                       # 1 = paint left, 0 = peeled
    rim = np.clip(blur(1 - p, 5) - (1 - p), 0, 1) * 2
    under = mixc(C(172, 161, 144) * one[..., None], C(142, 130, 116) * one[..., None], mid) * (0.82 + 0.3 * fine[..., None])
    layer2 = sm(noise(seed + 5, 2, 30, 1.4), 0.52, 0.56) * (1 - p)          # an older whitewash coat
    under = mixc(under, C(196, 190, 176) * one[..., None], layer2 * 0.75)
    paint = (0.86 + 0.10 * mid + 0.06 * (fine - 0.5))[..., None] * C(255, 253, 248)
    fade = noise(seed + 3, 1, 6, 1.2); paint = mixc(paint, paint * 0.5 + 0.48, sm(fade, .5, 1) * 0.35)
    streak = sm(noise(seed + 4, 6, 400, 0.9, 1.0, 14.0), 0.62, 0.98)         # vertical runs
    crack = np.abs(noise(seed + 6, 3, 40, 1.5) - 0.5); crack = 1 - sm(crack, 0.0, 0.006)
    crack *= sm(noise(seed + 7, 1, 5, 1.2), 0.55, 0.7)
    c = mixc(under, paint, p); c = c * (1 - 0.28 * streak[..., None]) * (1 - 0.45 * rim[..., None]) * (1 - 0.55 * crack[..., None])
    h = p * 0.9 + 0.10 * mid + 0.07 * fine - 0.5 * crack
    save(name, c, h, 5, 0.86 + 0.1 * (fine - .5) - 0.04 * p, p * (1 - .25 * streak), np.clip(rim + crack + streak * .5, 0, 1))

def stone():
    cw, ch = 4, 8; row = np.floor(yy * ch); u = xx * cw + 0.5 * (row % 2); col = np.floor(u) % cw
    fx = np.minimum(u % 1, 1 - u % 1) / cw; fy = np.minimum(yy * ch % 1, 1 - yy * ch % 1) / ch
    wob = (noise(31, 8, 60, 1.2) - .5) * .004
    d = np.minimum(fx, fy) + wob; j = sm(d, 0.003, 0.0075)
    r = np.random.default_rng(3).uniform(size=(ch, cw)); t = r[(row.astype(int) % ch), col.astype(int)]
    fine = noise(32, 40, 700, .7); mid = noise(33, 5, 50, 1.2); pit = sm(noise(34, 30, 160, .8), .80, .9)
    base = mixc(C(186, 152, 108) * one[..., None], C(146, 112, 78) * one[..., None], t * .8 + .2 * mid) * (0.86 + .24 * fine[..., None])
    soot = sm(noise(35, 1, 60, 1.5, 1, 2.5), .45, 1.1); base = base * (1 - .42 * soot[..., None]) * (1 - .35 * pit[..., None])
    c = mixc(C(118, 104, 88) * (0.85 + .2 * fine[..., None]), base, j)
    save("stone", c, j * .9 + .25 * mid + .12 * fine + .12 * t - .3 * pit, 6, .88 + .08 * (fine - .5), one * 0, np.clip((1 - j) + pit + soot * .4, 0, 1))

def concrete():
    fine = noise(41, 60, 800, .5); mid = noise(42, 4, 50, 1.2); st = sm(noise(43, 1, 80, 1.5, 1, 2.5), .45, 1.1)
    run = sm(noise(44, 5, 300, .9, 1, 12), .6, .95); hole = sm(noise(45, 60, 200, .4), .9, .94)
    c = (C(158, 153, 144) * (0.80 + .22 * mid[..., None] + .12 * fine[..., None])) * (1 - .35 * st[..., None]) * (1 - .25 * run[..., None]) * (1 - .4 * hole[..., None])
    save("concrete", c, .3 * mid + .15 * fine - .4 * hole, 5, .9 + .06 * (fine - .5), one * 0.35, np.clip(st * .6 + run * .5 + hole, 0, 1))

def metal():
    fine = noise(51, 50, 700, .6); mid = noise(52, 3, 40, 1.3); ru = sm(mid * .55 + fine * .45, .70, .80)
    paint = (0.84 + .1 * fine)[..., None] * C(250, 250, 250); rust = mixc(C(112, 62, 34) * one[..., None], C(70, 42, 28) * one[..., None], fine)
    save("metal", mixc(paint, rust, ru), (1 - ru) * .3 + .2 * fine * ru, 4, .45 + .4 * ru + .1 * fine, 1 - ru, ru)

def shutter():
    n = 22; w = (yy * n) % 1; prof = np.sqrt(np.clip(1 - (2 * w - 1) ** 2, 0, 1)); gap = sm(np.minimum(w, 1 - w), 0.02, .10)
    fine = noise(61, 60, 700, .6); mid = noise(62, 2, 30, 1.3); ru = sm(mid * .65 + fine * .2 + (1 - gap) * .28, .62, .78)
    paint = (0.72 + .16 * mid + .06 * fine)[..., None] * C(246, 246, 246) * (0.55 + .45 * gap[..., None])
    dirt = sm(noise(63, 1, 12, 1.2), .5, .95)
    c = mixc(paint, C(104, 64, 40) * (0.7 + .5 * fine[..., None]), ru) * (1 - .3 * dirt[..., None])
    dent = blur(noise(64, 2, 9, 1.4), 20)
    save("shutter", c, prof * 1.6 + dent * .9 + .05 * fine, 9, .42 + .35 * ru + .2 * dirt, (1 - ru) * .9, np.clip((1 - gap) + ru, 0, 1))

def wood():
    g = noise(71, 4, 500, .8, 1.0, 14.0); fine = noise(72, 60, 600, .6, 1, 5); pl = (xx * 6) % 1; seam = sm(np.minimum(pl, 1 - pl), .01, .03)
    wear = sm(noise(73, 2, 120, 1.0, 1, 5), .64, .80)
    bare = mixc(C(122, 84, 54) * one[..., None], C(78, 52, 34) * one[..., None], g); paint = (0.8 + .16 * fine)[..., None] * C(245, 245, 245)
    c = mixc(paint, bare, wear) * (0.35 + .65 * seam[..., None])
    save("wood", c, seam * .6 + .25 * g + .2 * (1 - wear), 5, .7 + .2 * wear, 1 - wear, np.clip(1 - seam + wear * .3, 0, 1))

def fabric():
    weave = .5 + .25 * np.sin(xx * 2 * np.pi * 220) + .25 * np.sin(yy * 2 * np.pi * 220); fold = noise(81, 2, 30, 1.3, 1, 7); dirt = sm(noise(82, 1, 14, 1.2), .5, 1)
    c = (0.62 + .34 * fold + .06 * (weave - .5))[..., None] * C(255, 252, 246) * (1 - .35 * dirt[..., None])
    save("fabric", c, fold * 1.2 + .04 * weave, 5, one * .95, one * .95, dirt)

def slabs(name="slabs", spots=True):
    n = 5; gx, gy = xx * n, yy * n; row = np.floor(gy); ux = gx + .0 * row; i, jx = row.astype(int) % n, np.floor(ux).astype(int) % n
    r = np.random.default_rng(9); t = r.uniform(size=(n, n)); tilt = r.uniform(-1, 1, (n, n, 2)); brk = r.uniform(size=(n, n)) < .32
    wob = (noise(91, 10, 80, 1.1) - .5) * .05
    d = np.minimum(np.minimum(ux % 1, 1 - ux % 1), np.minimum(gy % 1, 1 - gy % 1)) + wob; j = sm(d, .015, .05)
    cr = 1 - sm(np.abs(noise(92, 3, 30, 1.4) - .5), 0, .008); cr *= brk[i, jx]
    miss = sm(noise(93, 2, 24, 1.3), .78, .82) * brk[i, jx]
    fine = noise(94, 60, 800, .5); mid = noise(95, 3, 40, 1.2)
    top = mixc(C(156, 148, 136) * one[..., None], C(122, 116, 106) * one[..., None], t[i, jx]) * (.82 + .2 * mid[..., None] + .12 * fine[..., None])
    soil = mixc(C(134, 112, 86) * one[..., None], C(98, 82, 64) * one[..., None], fine)
    m = j * (1 - miss) * (1 - cr); dust = sm(noise(96, 1, 12, 1.3), .5, .95)
    c = mixc(soil, top, m); c = mixc(c, C(168, 148, 118) * one[..., None], dust * .42)
    spit = sm(noise(97, 20, 90, .9), .9, .95); c = c * (1 - (.35 if spots else 0) * spit[..., None])
    h = m * .8 + .1 * fine + m * (tilt[i, jx, 0] * ((ux % 1) - .5) + tilt[i, jx, 1] * ((gy % 1) - .5)) * .5
    save(name, c, h, 7, .88 - .05 * m, one * 0, 1 - m)

def road():
    fine = noise(101, 100, 1000, .25); mid = noise(102, 3, 60, 1.1); big = noise(103, 1, 7, 1.3)
    cr = 1 - sm(np.abs(noise(104, 4, 60, 1.3) - .5), 0, .007); cr *= sm(noise(105, 1, 8, 1.2), .45, .65)
    patch = np.zeros((S, S), np.float32)
    for x0, y0, w, h in ((.05, .1, .3, .12), (.55, .3, .12, .4), (.2, .6, .25, .22), (.75, .8, .2, .14)):
        wb = (noise(106, 6, 80, 1.2) - .5) * .012
        patch = np.maximum(patch, sm(np.minimum(np.minimum(xx - x0, x0 + w - xx), np.minimum(yy - y0, y0 + h - yy)) + wb, 0, .003)); pot = sm(noise(107, 2, 14, 1.5), .9, .93)
    c = C(96, 94, 91) * (.72 + .34 * fine[..., None] + .18 * mid[..., None]); c = mixc(c, C(58, 57, 56) * (.8 + .3 * fine[..., None]), patch * .8)
    c = mixc(c, C(150, 132, 106) * (.85 + .2 * fine[..., None]), np.clip(sm(big, .55, 1) * .45 + pot * .7, 0, 1)); c = c * (1 - .5 * cr[..., None])
    oil = sm(noise(108, 3, 20, 1.4), .84, .95); c = c * (1 - .4 * oil[..., None])
    save("road", c, .35 * fine + .3 * mid + .25 * patch - .6 * cr - .8 * pot, 5, .88 - .25 * oil - .08 * patch, one * 0, np.clip(cr + pot, 0, 1))

def goods():
    r = np.random.default_rng(12); im = np.zeros((1024, 1024, 3), np.float32) + C(46, 36, 28); rows = 8; H = 1024 // rows
    for k in range(rows):
        x = 4; base = (k + 1) * H - 12; im[base:base + 10] = C(116, 92, 66) * r.uniform(.7, 1)
        kind = r.integers(3)
        while x < 1016:
            w = int(r.integers(16, 62)); h = int(r.uniform(.45, .9) * (H - 16)); col = np.array([r.uniform(.15, .95), r.uniform(.1, .85), r.uniform(.08, .8)]); col = (col * .72 + col.mean() * .28) * .9
            rep = int(r.integers(1, 5))
            for _ in range(rep):
                if x + w > 1020: break
                sh = np.linspace(.75, 1.05, w)[None, :, None] * (np.linspace(1.05, .8, h)[:, None, None])
                im[base - h:base, x:x + w - 2] = (col * sh)[:, :w - 2]
                im[base - int(h * .7):base - int(h * .4), x + 3:x + w - 5] = np.clip(.95 - col * .6, .05, .85)
                x += w
            x += int(r.integers(1, 8))
        im[k * H:k * H + 18] *= .45
    Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).save(OUT / "goods_c.jpg", quality=92); print("goods")

def paint():
    fine = noise(121, 60, 800, .5); mid = noise(122, 2, 40, 1.3); ru = sm(mid * .5 + fine * .5, .80, .88); dust = sm(noise(123, 1, 14, 1.2), .4, 1)
    c = mixc((0.90 + .05 * fine)[..., None] * C(252, 252, 252), C(96, 58, 36) * (.7 + .5 * fine[..., None]), ru)
    save("paint", c, .05 * fine - .1 * ru, 2, .34 + .22 * dust + .35 * ru, 1 - ru, dust * .6 + ru * .4)

def shelves():
    """4 x 2 atlas of shop back walls: grocery, cloth, pharmacy, books / electronics, hardware, food, shoes + watches"""
    r = np.random.default_rng(77); N = 1024; out = np.zeros((2 * N, 4 * N, 3), np.float32)
    def grad(h, w): return np.linspace(.72, 1.06, w)[None, :, None] * np.linspace(1.06, .78, h)[:, None, None]
    def col(s=.6, lo=.12, hi=.9): c = r.uniform(lo, hi, 3); return c * s + c.mean() * (1 - s)
    def rows(n, wood): 
        im = np.zeros((N, N, 3), np.float32) + wood * .35; H = N // n
        for k in range(n): im[(k + 1) * H - 14:(k + 1) * H - 2] = wood; im[k * H:k * H + 22] *= .5
        for x in range(0, N, 341): im[:, x:x + 10] = wood * .8
        return im, H
    def put(im, x, b, w, h, c):
        x, b, w, h = int(x), int(b), int(w), int(h)
        if w < 3 or h < 3 or x < 0 or x + w > N or b - h < 0: return
        im[b - h:b, x:x + w] = c * grad(h, w)
    cells = []
    im, H = rows(7, C(150, 118, 84))                                             # grocery: packets and tins
    for k in range(7):
        x = 14
        while x < N - 40:
            w, h, c = r.integers(22, 66), r.uniform(.5, .86) * (H - 22), col(.7)
            for _ in range(r.integers(1, 6)):
                put(im, x, (k + 1) * H - 14, w - 3, h, c); put(im, x + w * .14, (k + 1) * H - 14 - h * .28, w * .64, h * .34, np.clip(1.05 - c, .1, .95)); x += w
            x += r.integers(0, 10)
    cells.append(im)
    im, H = rows(6, C(170, 140, 104))                                            # cloth: stacked bolts
    for k in range(6):
        x = 14
        while x < N - 70:
            w = r.integers(70, 120); y = (k + 1) * H - 14
            while y > k * H + 40:
                h = r.integers(14, 26); put(im, x, y, w - 4, h - 2, col(.75, .1, .85)); y -= h
            x += w
    cells.append(im)
    im, H = rows(9, C(222, 224, 220))                                            # pharmacy: small white boxes
    for k in range(9):
        x = 14
        while x < N - 34:
            w, h = r.integers(18, 44), r.uniform(.45, .8) * (H - 22); put(im, x, (k + 1) * H - 14, w - 2, h, C(236, 236, 232)); put(im, x, (k + 1) * H - 14 - h * .55, w - 2, h * .28, col(.8, .15, .75)); x += w
    cells.append(im)
    im, H = rows(7, C(120, 86, 58))                                              # books: thin spines
    for k in range(7):
        x = 12
        while x < N - 26:
            w, h = r.integers(8, 24), r.uniform(.66, .9) * (H - 22); put(im, x, (k + 1) * H - 14, w - 1, h, col(.55, .1, .8)); put(im, x + 1, (k + 1) * H - 14 - h * .6, w - 3, 7, C(220, 200, 140)); x += w
    cells.append(im)
    im, H = rows(5, C(196, 198, 202))                                            # electronics: dark screens, fans
    for k in range(5):
        x = 16
        while x < N - 150:
            w, h = r.integers(90, 190), r.uniform(.6, .85) * (H - 24); put(im, x, (k + 1) * H - 14, w - 8, h, C(34, 35, 38)); put(im, x + 8, (k + 1) * H - 22, w - 24, h - 18, C(*[int(v) for v in r.uniform(20, 90, 3)])); x += w
    cells.append(im)
    im, H = rows(8, C(110, 112, 112))                                            # hardware: coils, tools, tins
    for k in range(8):
        x = 14
        while x < N - 60:
            w, h = r.integers(24, 70), r.uniform(.35, .85) * (H - 22); put(im, x, (k + 1) * H - 14, w - 5, h, col(.35, .12, .62)); x += w
    cells.append(im)
    im = np.zeros((N, N, 3), np.float32) + C(206, 198, 178)                      # eating place: tiles, menu, pots
    for y in range(N // 2, N, 48):
        for x in range(0, N, 48): im[y:y + 45, x:x + 45] = (C(226, 228, 220) if (x // 48 + y // 48) % 2 else C(92, 136, 124)) * r.uniform(.88, 1.02)
    for x in (60, 560): im[110:420, x:x + 400] = C(120, 36, 30); im[120:410, x + 10:x + 390] = C(238, 220, 170)
    for x in (90, 590):
        for k in range(7): im[150 + k * 36:150 + k * 36 + 12, x:x + int(r.uniform(160, 320))] = C(70, 40, 30)
    for x in range(40, N - 120, 150):
        h = int(r.integers(90, 150)); put(im, x, 700, 110, h, C(176, 178, 180)); put(im, x - 8, 700 - h + 14, 126, 14, C(206, 208, 210))
    im[700:716] = C(120, 96, 70); cells.append(im)
    im, H = rows(8, C(206, 190, 160))                                            # shoes, watches, glasses
    for k in range(8):
        x = 18
        while x < N - 60: w = r.integers(40, 62); put(im, x, (k + 1) * H - 14, w - 12, H * .34, col(.4, .05, .6)); put(im, x, (k + 1) * H - 14, (w - 12) * .55, H * .52, col(.4, .05, .6)); x += w
    cells.append(im)
    for i, c in enumerate(cells): out[(i // 4) * N:(i // 4 + 1) * N, (i % 4) * N:(i % 4 + 1) * N] = c * (0.9 + .14 * r.standard_normal((N, N, 1)).astype(np.float32) * .25)
    print("shelves: kept the user's photos")

for f in (paint, lambda: plaster("plaster", 11, 0.30), lambda: plaster("plasterold", 21, 0.37), stone, concrete, metal, shutter, wood, fabric, slabs, road, lambda: slabs("paving", False)): f()
