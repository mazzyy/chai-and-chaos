"""Real 3D shop stock (no pictures of shelves): shelving units filled with folded cloth, shoes, packets, jars, bottles, books ...
shelf_wall(f, rng, cat, u0, u1, v0, H, w) fills the wall of frame f (u along the wall, w = wall plane, stock stands in front of it)."""
import math

import numpy as np

import kit as K

L = K.lin
CLOTH = [L(*c) for c in ((146, 42, 48), (34, 66, 112), (222, 214, 196), (70, 104, 74), (190, 140, 60), (96, 52, 88), (180, 170, 152), (44, 48, 60), (206, 156, 150), (112, 140, 160), (140, 92, 62), (228, 224, 216), (60, 92, 96), (166, 84, 60))]
BOOK = [L(*c) for c in ((92, 34, 34), (36, 52, 84), (52, 74, 50), (150, 124, 84), (60, 52, 46), (188, 176, 150), (110, 66, 40), (44, 44, 48))]
BOTTLE = [L(*c) for c in ((190, 120, 150), (90, 140, 190), (120, 170, 110), (226, 222, 210), (200, 170, 80), (110, 80, 150))]
LEATHER = [L(*c) for c in ((86, 52, 34), (24, 22, 22), (128, 84, 52), (60, 38, 30), (150, 118, 84))]
ROWS = {0: 6, 1: 6, 2: 8, 3: 7, 4: 5, 5: 6, 7: 7, 8: 8, 9: 7}
SHELF = {0: L(128, 100, 72), 1: L(186, 180, 166), 2: L(214, 214, 210), 3: L(96, 66, 46), 4: L(140, 144, 148), 5: L(98, 100, 102), 7: L(206, 196, 166), 8: L(120, 104, 84), 9: L(136, 110, 80)}


def sub(f, origin, d, n, seed):
    s = K.Frame.__new__(K.Frame)
    s.m, s.a, s.L, s.seed, s.d, s.n, s.up = f.m, origin, 1.0, seed, d, n, np.array([0, 1.0, 0])
    return s


def crop(cat, rng, w=.09, h=.1):
    """a small piece of the user's shelf photo: becomes the printed front of one packet"""
    cx, cy = cat % 4 / 4, cat // 4 / 4
    a, b = cx + .01 + rng.random() * (.23 - w / 4), cy + .01 + rng.random() * (.23 - h / 4)
    return [(a, b + h / 4), (a + w / 4, b + h / 4), (a + w / 4, b), (a, b)]


def packet(f, rng, cat, u, v, w, bw, h, d, col):
    f.box("plastic", u, u + bw, v, v + h, w, w + d - .002, col, .9, bottom=False)
    f.rect("goods", u, u + bw, v, v + h, w + d, (1, 1, 1), .95, crop(cat, rng))


def can(f, u, v, w, r, h, col, mat="plastic", cap=None, k=10):
    a = f.P(u, v, w)
    K.tube(f.m, mat, a, a + f.up * h, r, r, col, .9, f.seed, k, True)
    if cap:
        K.tube(f.m, mat, a + f.up * h, a + f.up * (h + r * .35), r * .92, r * .9, cap, .9, f.seed, k, True)


def bottle(f, rng, u, v, w, r, h, col, cap):
    a, up = f.P(u, v, w), f.up
    K.tube(f.m, "plastic", a, a + up * h * .62, r, r, col, .9, f.seed, 9)
    K.tube(f.m, "plastic", a + up * h * .62, a + up * h * .78, r, r * .38, col, .9, f.seed, 9)
    K.tube(f.m, "plastic", a + up * h * .78, a + up * h, r * .42, r * .42, cap, .9, f.seed, 8, True)


def fold(f, rng, u, v, w, bw, h, d, col):
    """one folded cloth: rounded front edge"""
    j = rng.uniform(-.015, .015)
    u0, u1, w1 = u + rng.uniform(0, .012), u + bw - rng.uniform(0, .012), w + d + j
    P, m = f.P, f.m
    pr = [(v, w1 - h * .35), (v + h * .25, w1), (v + h * .75, w1), (v + h, w1 - h * .35)]
    nn = [np.array(f.n) * .6 - f.up * .8, np.array(f.n), np.array(f.n) * .6 + f.up * .8]
    for (va, wa), (vb, wb), n in zip(pr[:-1], pr[1:], nn):
        m.quad("fabric", [P(u0, va, wa), P(u1, va, wa), P(u1, vb, wb), P(u0, vb, wb)], n, [(u0, -va), (u1, -va), (u1, -vb), (u0, -vb)], col, .95, f.seed)
    for uu, n in ((u0, -f.d), (u1, f.d)):
        m.quad("fabric", [P(uu, v, w), P(uu, v, w1 - .01), P(uu, v + h, w1 - .01), P(uu, v + h, w)], n, [(w, -v), (w1, -v), (w1, -v - h), (w, -v - h)], col, .8, f.seed)


def shoe(f, rng, u, v, w, col, sandal):
    """points out of the shelf; about 27 cm long"""
    st = [(0, .038, .085), (.05, .042, .09), (.11, .036, .07), (.17, .044, .058), (.225, .04, .045), (.262, .016, .022)]
    if sandal:
        st = [(a, b, c * .42) for a, b, c in st]
    rings = []
    for z, hw, h in st:
        rings.append([f.P(u + hw * math.cos(t), v + .014 + h * math.sin(t), w + z) for t in np.linspace(0, math.pi, 7)])
    R = np.array(rings)
    for i in range(len(R) - 1):
        for j in range(6):
            q = [R[i, j], R[i + 1, j], R[i + 1, j + 1], R[i, j + 1]]
            t = [math.pi * x / 6 for x in (j, j, j + 1, j + 1)]
            n = np.array([f.d * math.cos(x) + f.up * math.sin(x) for x in t])
            f.m.quad("leather", q, n, [(0, 0)] * 4, col, .9, f.seed)
    f.box("rubber", u - .04, u + .04, v, v + .016, w, w + .262, (.02, .018, .016), .8, bottom=False)
    if sandal:
        for z in (.1, .17):
            f.box("leather", u - .045, u + .045, v + .03, v + .06, w + z, w + z + .035, col, .9, bottom=False)


def kameez(f, rng, u, vtop, w, col):
    """hanging shirt on a rod: body, sleeves, soft folds"""
    H, hw, K_ = rng.uniform(.75, 1.0), .24, 6
    xs = np.linspace(-1, 1, K_ + 1)
    dep = [.025 * math.sin(i * 2.4 + u * 9) for i in range(K_ + 1)]
    for a, b, da, db in zip(xs[:-1], xs[1:], dep[:-1], dep[1:]):
        for s in (1, -1):
            for t0, t1 in ((0, .45), (.45, 1)):
                hw0, hw1 = hw * (.82 + .25 * t0), hw * (.82 + .25 * t1)
                sh = lambda x, t: (-.06 * abs(x)) if t == 0 else 0
                q = [f.P(u + a * hw1, vtop - .06 - H * t1, w + s * (.03 + da * (1 + t1))), f.P(u + b * hw1, vtop - .06 - H * t1, w + s * (.03 + db * (1 + t1))),
                     f.P(u + b * hw0, vtop - .06 - H * t0 + sh(b, t0), w + s * (.02 + db * t0)), f.P(u + a * hw0, vtop - .06 - H * t0 + sh(a, t0), w + s * (.02 + da * t0))]
                f.m.quad("fabric", q, f.n * s, [(a * hw, H * t1), (b * hw, H * t1), (b * hw, H * t0), (a * hw, H * t0)], col, .95, f.seed)
    for s in (-1, 1):
        A, B = f.P(u + s * hw * .8, vtop - .14, w), f.P(u + s * hw * 1.35, vtop - .62, w)
        K.tube(f.m, "fabric", A, B, .075, .06, tuple(c * .95 for c in col), .9, f.seed, 7)
    K.tube(f.m, "metal", f.P(u, vtop + .05, w), f.P(u, vtop - .06, w), .004, .004, (.1, .1, .1), .8, f.seed, 3)


def shelf_wall(f, rng, cat, u0, u1, v0, H, w):
    if u1 - u0 < .5:
        return
    n, D, sc, P = ROWS.get(cat, 6), .33, SHELF.get(cat, L(120, 100, 80)), f.P
    f.rect("wood", u0, u1, v0, H, w + .01, tuple(c * .55 for c in sc), .6)
    rh = (H - v0 - .12) / n
    for i in range(n + 1):
        v = v0 + .08 + i * rh
        f.box("wood", u0, u1, v - .025, v, w + .012, w + D, sc, .75)
    nd = max(1, round((u1 - u0) / 1.1))
    for i in range(nd + 1):
        u = u0 + (u1 - u0) * i / nd
        f.box("wood", max(u0, u - .015), min(u1, u + .015), v0, H - .02, w + .012, w + D + .01, sc, .7, top=False, bottom=False)
    for r in range(n):
        v, top = v0 + .081 + r * rh, rh - .04
        for b in range(nd):
            x, xe = u0 + (u1 - u0) * b / nd + .03, u0 + (u1 - u0) * (b + 1) / nd - .03
            while x < xe - .05:
                if cat == 1:
                    bw = min(rng.uniform(.27, .36), xe - x)
                    if bw < .18:
                        break
                    if rng.random() < .12:
                        for k in range(int(bw / .085)):          # bolts standing upright
                            K.tube(f.m, "fabric", P(x + .045 + k * .085, v, w + .17), P(x + .045 + k * .085, v + top * .92, w + .17), .042, .042, rng.choice(CLOTH), .95, f.seed, 9, True)
                    else:
                        y, pal = v, rng.sample(CLOTH, 4)
                        lim = v + top * rng.uniform(.6, .97)
                        while y < lim - .03:
                            h = rng.uniform(.028, .05)
                            fold(f, rng, x, y, w + .02, bw, h, rng.uniform(.25, .29), rng.choice(pal))
                            y += h + .002
                        f.rect("fabric", x, x + bw, y, y, w, pal[0])
                        f.m.quad("fabric", [P(x, y, w + .02), P(x + bw, y, w + .02), P(x + bw, y, w + .28), P(x, y, w + .28)], f.up, [(0, 0), (bw, 0), (bw, .3), (0, .3)], pal[0], .95, f.seed)
                    x += bw + .015
                elif cat == 7:
                    if r >= n - 1:                               # boxes on the top row
                        bw = rng.uniform(.18, .22)
                        if x + bw > xe:
                            break
                        for k in range(int(top / .12)):
                            f.box("plastic", x, x + bw, v + k * .115, v + k * .115 + .11, w + .03, w + .3, rng.choice((L(190, 172, 140), L(150, 60, 50), L(60, 80, 110), L(206, 204, 198))), .85, bottom=False)
                        x += bw + .02
                        continue
                    if x + .22 > xe:
                        break
                    col, sd = rng.choice(LEATHER), rng.random() < .45
                    shoe(f, rng, x + .055, v, w + .045, col, sd)
                    shoe(f, rng, x + .16, v, w + .04, col, sd)
                    x += rng.uniform(.23, .27)
                elif cat == 3:
                    bw, h = rng.uniform(.018, .045), rng.uniform(.6, .93) * top
                    if x + bw > xe:
                        break
                    f.box("leather", x, x + bw - .002, v, v + h, w + .06, w + rng.uniform(.23, .27), rng.choice(BOOK), .85, bottom=False)
                    x += bw
                elif cat in (8, 9):
                    rad = rng.uniform(.026, .04) if cat == 8 else rng.uniform(.026, .036)
                    if x + rad * 2 > xe:
                        break
                    col = rng.choice(CLOTH if cat == 8 else BOTTLE)
                    for k in range(2):
                        if cat == 8:
                            can(f, x + rad, v, w + .12 + k * .09, rad, min(top * .7, rng.uniform(.1, .13)), col, "fabric", L(196, 176, 140), 9)
                        else:
                            bottle(f, rng, x + rad, v, w + .12 + k * .09, rad, min(top * .85, rng.uniform(.17, .23)), col, rng.choice(((.02, .02, .02), L(226, 222, 214))))
                    x += rad * 2 + .008
                elif cat == 2:
                    if rng.random() < .3:
                        rad = rng.uniform(.026, .034)
                        bottle(f, rng, x + rad, v, w + .2, rad, min(top * .85, .16), L(86, 44, 20), L(224, 224, 220))
                        x += rad * 2 + .008
                    else:
                        bw, h = rng.uniform(.05, .11), rng.uniform(.45, .85) * top
                        if x + bw > xe:
                            break
                        packet(f, rng, 2, x, v, w + .1, bw, h, .13, L(226, 226, 222))
                        x += bw + .004
                elif cat == 4:
                    bw = rng.choice((.46, .3, .22, .12, .12))
                    if x + bw > xe:
                        x += .1
                        continue
                    h = min(top * .95, bw * .8)
                    if bw > .4:                                  # television
                        c = L(*rng.choice(((60, 56, 52), (120, 112, 100))))
                        f.box("plastic", x, x + bw, v, v + h, w + .03, w + .3, c, .8, bottom=False)
                        f.box("plastic", x + .03, x + bw * .74, v + .04, v + h - .03, w + .3, w + .312, (.012, .012, .012), .9, bottom=False)
                        f.rect("glass", x + .045, x + bw * .72, v + .055, v + h - .045, w + .3135, (.05, .06, .06), .9)
                        for k in range(2):
                            K.tube(f.m, "rim", P(x + bw * .87, v + h * (.75 - k * .2), w + .3), P(x + bw * .87, v + h * (.75 - k * .2), w + .325), .022, .02, L(150, 150, 148), .9, f.seed, 10, True)
                    elif bw > .28:                               # table fan
                        c, R = P(x + bw / 2, v + h * .62, w + .2), min(h * .36, .13)
                        K.tube(f.m, "rim", P(x + bw / 2, v, w + .17), P(x + bw / 2, v + h * .5, w + .17), .015, .012, L(190, 188, 180), .8, f.seed, 8)
                        K.tube(f.m, "plastic", P(x + bw / 2, v, w + .17), P(x + bw / 2, v + .025, w + .17), .08, .07, L(190, 188, 180), .8, f.seed, 14, True)
                        for rr in (1, .72, .44):
                            for k in range(16):
                                t0, t1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
                                K.tube(f.m, "rim", c + (f.d * math.cos(t0) + f.up * math.sin(t0)) * R * rr, c + (f.d * math.cos(t1) + f.up * math.sin(t1)) * R * rr, .004, .004, L(176, 174, 168), .9, f.seed, 3)
                        for k in range(4):
                            t = k * math.pi / 2 + .4
                            q = [c, c + (f.d * math.cos(t) + f.up * math.sin(t)) * R * .85, c + (f.d * math.cos(t + .9) + f.up * math.sin(t + .9)) * R * .85]
                            f.m.tri("plastic", q, f.n, [(0, 0)] * 3, L(110, 140, 160), .9, f.seed)
                    elif bw > .2:                                # radio / speaker
                        f.box("plastic", x, x + bw, v, v + h, w + .1, w + .24, L(*rng.choice(((40, 38, 36), (120, 100, 80), (150, 148, 142)))), .85, bottom=False)
                        K.tube(f.m, "rubber", P(x + bw * .32, v + h * .5, w + .24), P(x + bw * .32, v + h * .5, w + .25), h * .32, h * .28, (.02, .02, .02), .9, f.seed, 14, True)
                        f.box("rim", x + bw * .6, x + bw * .92, v + h * .55, v + h * .8, w + .24, w + .246, L(180, 180, 176), .9)
                    else:
                        packet(f, rng, 5, x, v, w + .14, bw, min(top * .7, .18), .07, L(220, 218, 212))
                    x += bw + .015
                elif cat == 5:
                    rad = rng.choice((.05, .07, .085))
                    if x + rad * 2 > xe:
                        x += .05
                        continue
                    if rng.random() < .65:
                        for k in range(max(1, int(top / (rad * 2.3)))):
                            can(f, x + rad, v + k * rad * 2.05, w + .18, rad, rad * 1.95, rng.choice(BOOK + CLOTH[:4]), "rim", L(150, 150, 150), 12)
                    else:                                        # coil of wire
                        for k in range(3):
                            c = P(x + rad, v + .02 + k * .035, w + .18)
                            for q in range(10):
                                t0, t1 = 2 * math.pi * q / 10, 2 * math.pi * (q + 1) / 10
                                K.tube(f.m, "rubber", c + (f.d * math.cos(t0) + f.n * math.sin(t0)) * rad * .8, c + (f.d * math.cos(t1) + f.n * math.sin(t1)) * rad * .8, .02, .02, rng.choice((L(150, 40, 34), (.02, .02, .02), L(40, 80, 140))), .8, f.seed, 5)
                    x += rad * 2 + .02
                else:                                            # grocery
                    t = rng.random()
                    if t < .12 and r < 2:
                        if x + .17 > xe:
                            break
                        can(f, x + .08, v, w + .18, .075, min(top * .72, .2), L(*rng.choice(((170, 110, 50), (196, 160, 96), (150, 60, 40), (120, 96, 60)))), "plastic", L(150, 30, 28), 12)
                        x += .17
                    elif t < .2:
                        if x + .07 > xe:
                            break
                        bottle(f, rng, x + .035, v, w + .2, .034, min(top * .9, .27), L(170, 130, 40), L(190, 160, 30))
                        x += .075
                    else:
                        bw = rng.uniform(.07, .15)
                        if x + bw > xe:
                            break
                        h, y = rng.uniform(.07, .2), v
                        col = rng.choice(CLOTH)
                        while y + h < v + top:
                            packet(f, rng, 0, x + rng.uniform(0, .006), y, w + .08, bw - .008, h, rng.uniform(.17, .2), col)
                            y += h + .002
                            if rng.random() < .35:
                                break
                        x += bw


def stock(f, rng, cat, u0, u1, v0, H, D, covered=()):
    """whole shop: back wall, both side walls, hanging goods. covered: back-wall (u0, u1) spans where a real 3D prop
    stands (shop_props.py): no procedural shelf there"""
    P = f.P
    if cat == 6:                                                 # eating place: tiles (photo, lower half), shelf with real pots
        cx, cy, e = cat % 4 / 4, cat // 4 / 4, .004
        q = [(cx + e, cy + .25 - e), (cx + .25 - e, cy + .25 - e), (cx + .25 - e, cy + .25 * .62), (cx + e, cy + .25 * .62)]
        f.rect("goods", u0, u1, v0, v0 + 1.35, -D, (1, 1, 1), .85, q)
        f.rect("wcream", u0, u1, v0 + 1.35, H, -D, (1, 1, 1), .75)
        f.box("wood", u0 + .1, u1 - .1, v0 + 1.45, v0 + 1.49, -D, -D + .34, L(70, 56, 46), .5)
        x = u0 + .35
        while x < u1 - .35:
            r, h = rng.uniform(.12, .2), rng.uniform(.14, .26)
            a = P(x, v0 + 1.49, -D + .2)
            K.tube(f.m, "rim", a, a + f.up * h, r * .94, r, L(140, 140, 142), .7, f.seed, 18)
            K.tube(f.m, "rim", a + f.up * h, a + f.up * (h + .015), r * 1.06, r * 1.05, L(150, 150, 152), .8, f.seed, 18, True)
            x += r * 2 + rng.uniform(.04, .12)
        for k in range(int((u1 - u0 - .5) / .16)):               # ladles
            u = u0 + .25 + k * .16
            if rng.random() < .6:
                K.tube(f.m, "rim", P(u, v0 + 1.4, -D + .05), P(u, v0 + 1.05, -D + .05), .008, .008, L(170, 170, 172), .8, f.seed, 5)
                K.tube(f.m, "rim", P(u, v0 + 1.05, -D + .05), P(u, v0 + .99, -D + .06), .02, .05, L(170, 170, 172), .8, f.seed, 12, True)
        return
    a = u0 + .02
    for c0, c1 in sorted(covered) + [(u1 - .02, u1)]:
        if c0 - a > .6:
            shelf_wall(f, rng, cat, a, c0 - .02, v0, H - .25, -D)
        a = max(a, c1 + .02)
    for side in (0, 1):
        if side == 0:
            s = sub(f, P(u0, 0, -D), f.n, f.d, f.seed)
        else:
            s = sub(f, P(u1, 0, -D), f.n, -f.d, f.seed)
        shelf_wall(s, rng, cat, .36, D - .75, v0, H - .35, 0.0)
    if cat in (1, 8):
        f.rod("metal", (u0 + .15, H - .16, -.42), (u1 - .15, H - .16, -.42), .014, (.12, .12, .12))
        u = u0 + .4
        while u < u1 - .35:
            if rng.random() < .75:
                kameez(f, rng, u, H - .2, -.42, rng.choice(CLOTH))
            u += rng.uniform(.5, .72)
