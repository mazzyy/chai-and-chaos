"""DHA / Clifton villa kit: one 500 sq yd plot = boundary wall + gates + guard room + yard + 2-storey house + roof clutter.
Our own designs in the local style (V1 modern box, V2 stone & stucco, V3 1980s Clifton modernist), not copies of real houses.
Mesh space as kit.py: metres, x = east, y = up, z = south. A plot is built in its own (u, v) frame:
u along the street, v away from the road (v = 0 is the outer face of the front boundary wall)."""
import math

import numpy as np

import kit as K
from kit import Frame, lin, tube

UP = np.array([0, 1.0, 0])
P0, PL, FH = .15, .75, 3.3          # yard level, house plinth top, floor height
WALL_H, WALL_T = 2.3, .23


class PF:
    """plot frame: origin o (x, z) at the front-left corner, t along the street, n into the plot"""

    def __init__(s, o, t, n, seed):
        s.o, s.t, s.n, s.seed = np.array(o, float), np.array(t, float), np.array(n, float), seed

    def xz(s, u, v):
        return s.o + s.t * u + s.n * v

    def P(s, u, v, y):
        q = s.xz(u, v)
        return np.array([q[0], y, q[1]])

    def face(s, m, side, u0, u1, v0, v1):
        if side == "front":
            return Frame(m, s.xz(u0, v0), s.xz(u1, v0), -s.n, s.seed)
        if side == "back":
            return Frame(m, s.xz(u1, v1), s.xz(u0, v1), s.n, s.seed)
        if side == "left":
            return Frame(m, s.xz(u0, v1), s.xz(u0, v0), -s.t, s.seed)
        return Frame(m, s.xz(u1, v0), s.xz(u1, v1), s.t, s.seed)

    def flat(s, m, mat, u0, u1, v0, v1, y, col, a=1.0, down=False):
        p = [s.P(u0, v0, y), s.P(u1, v0, y), s.P(u1, v1, y), s.P(u0, v1, y)]
        m.quad(mat, p, -UP if down else UP, [(q[0], q[2]) for q in p], col, a, s.seed)

    def box(s, m, mat, u0, u1, v0, v1, y0, y1, col, a=1.0, bottom=False, sides="front back left right"):
        for sd in sides.split():
            f = s.face(m, sd, u0, u1, v0, v1)
            f.rect(mat, 0, f.L, y0, y1, 0, col, a)
        s.flat(m, mat, u0, u1, v0, v1, y1, col, a * .8)
        if bottom:
            s.flat(m, mat, u0, u1, v0, v1, y0, col, a, down=True)


# ------------------------------------------------------------------ styles
def V(name, **k):
    d = dict(name=name, wall="cwhite", wcol=lin(250, 250, 248), base="cwhite", bcol=lin(250, 250, 248), accent="cgrey",
             acol=lin(255, 255, 255), frame=lin(22, 22, 24), bwall="cgrey", bwcol=lin(255, 255, 255), gate="slats", a=.85,
             parapet="cap", chajja=0.0, grille=False, cantilever=False, balcony=False, jaali=False)
    d.update(k)
    return d


STYLES = {
    "V1": [V("modern-white"), V("modern-grey", wall="cwhite2", acol=lin(200, 200, 200), bwcol=lin(210, 210, 210), gate="laser"),
           V("modern-warm", wcol=lin(246, 240, 228), acol=lin(236, 226, 210), bwall="cwhite2", bwcol=lin(240, 232, 218), gate="slats")],
    "V2": [V("stone-white", base="cslab", bcol=lin(255, 255, 255), bwall="cslab", bwcol=lin(255, 255, 255), gate="bars",
             frame=lin(56, 46, 38), parapet="glass", balcony=True, cantilever=False),
           V("stone-ivory", wall="cwhite2", wcol=lin(250, 244, 232), base="cslab", bcol=lin(236, 228, 214), bwall="cslab", bwcol=lin(236, 228, 214),
             gate="arched", frame=lin(40, 40, 42), parapet="glass", balcony=True)],
    "V3": [V("eighties-cream", wall="ccream", wcol=lin(255, 255, 255), base="ccream", bcol=lin(240, 236, 228), bwall="ccream",
             bwcol=lin(250, 246, 240), frame=lin(232, 230, 222), gate="ornate", a=.6, parapet="plain", chajja=.7, grille=True, jaali=True),
           V("eighties-white", wall="ccream", wcol=lin(236, 240, 238), base="ccream", bcol=lin(222, 222, 216), bwall="cwhite2",
             bwcol=lin(232, 230, 224), frame=lin(70, 96, 84), gate="teal", a=.55, parapet="plain", chajja=.6, grille=True),
           V("eighties-peach", wall="ccream", wcol=lin(250, 226, 206), base="ccream", bcol=lin(236, 210, 190), bwall="ccream",
             bwcol=lin(244, 222, 204), frame=lin(120, 84, 60), gate="ornate", a=.6, parapet="plain", chajja=.65, grille=True, jaali=True)],
}
for s in STYLES["V1"]:
    s["cantilever"] = True


# ------------------------------------------------------------------ openings
def fill(f, ha, hb, va, vb, kind, fr, rng, grille=False):
    D, g = .24, -.16
    if kind == "door":
        dc = lin(*rng.choice(((92, 62, 40), (60, 42, 30), (120, 86, 56))))
        f.rect("wood", ha, hb, va, vb, -D + .05, dc, .75)
        mid = (va + vb) / 2
        f.box("wood", ha + .12, hb - .12, va + .3, mid - .08, -D + .05, -D + .09, dc, .7)
        f.box("wood", ha + .12, hb - .12, mid + .08, vb - .22, -D + .05, -D + .09, dc, .7)
        f.box("metal", hb - .2, hb - .13, mid - .05, mid + .05, -D + .09, -D + .15, lin(196, 166, 92), .8)
        return
    f.rect("glass", ha, hb, va, vb, g, (1, 1, 1), 1)
    if rng.random() < .55:                                        # curtain behind the glass
        cc = lin(*rng.choice(((236, 228, 210), (210, 196, 170), (190, 200, 206), (226, 214, 196))))
        cw = (hb - ha) * rng.uniform(.25, .5)
        f.rect("fabric", ha + .04, ha + cw, va + .04, vb - .04, g - .06, cc, .9)
        if rng.random() < .5:
            f.rect("fabric", hb - cw, hb - .04, va + .04, vb - .04, g - .06, cc, .9)
    t = .055
    for a0, a1, b0, b1 in ((ha, hb, va, va + t), (ha, hb, vb - t, vb), (ha, ha + t, va, vb), (hb - t, hb, va, vb)):
        f.box("metal", a0, a1, b0, b1, g, g + .06, fr, .8)
    n = max(1, round((hb - ha) / (1.4 if kind == "glass" else .8)))
    for i in range(1, n):
        u = ha + (hb - ha) * i / n
        f.box("metal", u - .025, u + .025, va, vb, g, g + .06, fr, .8)
    if kind == "win" and vb - va > 1.3:
        tv = va + (vb - va) * .72
        f.box("metal", ha, hb, tv - .025, tv + .025, g, g + .06, fr, .8)
    if kind == "win":
        f.box("concrete", ha - .06, hb + .06, va - .06, va, 0, .06, lin(214, 210, 200), .7)     # sill
    if grille:
        gc = lin(*rng.choice(((30, 30, 30), (40, 60, 52), (90, 90, 86))))
        u = ha + .06
        while u < hb - .04:
            f.box("metal", u - .008, u + .008, va + .02, vb - .02, -.06, -.04, gc, .7)
            u += .12
        for vv in (va + .1, (va + vb) / 2, vb - .1):
            f.box("metal", ha + .03, hb - .03, vv - .012, vv + .012, -.07, -.03, gc, .7)


def openings(f, mat, col, a, u0, u1, v0, v1, holes, fr, rng, grille=False):
    """wall strip with holes [(ha, hb, va, vb, kind)], each filled"""
    f.wall(mat, u0, u1, v0, v1, [(h[0], h[1], h[2], h[3], 0) for h in holes], col, 0, a)
    for ha, hb, va, vb, kind in holes:
        fill(f, ha, hb, va, vb, kind, fr, rng, grille and kind != "door")


def chajja(f, ha, hb, vb, d, col, a):
    f.box("concrete", ha - .3, hb + .3, vb + .08, vb + .2, 0, d, col, a, back=False)


# ------------------------------------------------------------------ gates
def gate(m, pf, kind, u0, u1, h, rng):
    """leaf in the wall plane (v = WALL_T/2), seen from both sides"""
    v = WALL_T / 2
    blk = lin(18, 18, 20)
    f1 = pf.face(m, "front", u0, u1, v - .03, v + .03)
    f2 = pf.face(m, "back", u0, u1, v - .03, v + .03)
    for f in (f1, f2):
        L = f.L
        for a0, a1, b0, b1 in ((0, L, P0 + .05, P0 + .13), (0, L, h - .08, h), (0, .07, P0 + .05, h), (L - .07, L, P0 + .05, h)):
            f.box("metal", a0, a1, b0, b1, 0, .03, blk, .8)
        if kind == "slats":                                       # modern: horizontal wood-look slats, small gaps
            y = P0 + .16
            wc = lin(*rng.choice(((122, 84, 52), (92, 62, 40), (140, 104, 70))))
            while y < h - .12:
                f.box("wood", .07, L - .07, y, y + .11, 0, .025, wc, .8)
                y += .135
            for uu in np.linspace(L / 3, 2 * L / 3, 2):
                f.box("metal", uu - .03, uu + .03, P0 + .1, h - .05, .025, .04, blk, .8)
        elif kind == "bars":                                      # vertical black bars, solid plate band at eye height
            u = .14
            while u < L - .1:
                f.box("metal", u - .015, u + .015, P0 + .13, h - .08, .005, .025, blk, .8)
                u += .11
            f.box("metal", .07, L - .07, h - .75, h - .3, 0, .02, blk, .8)
            f.box("metal", .07, L - .07, P0 + .13, P0 + .6, 0, .02, blk, .8)
        elif kind == "laser":                                     # black laser-cut lattice panel + wood strip
            f.box("metal", .07, L * .62, P0 + .13, h - .08, 0, .02, blk, .8)
            for i_ in range(int((L * .62 - .1) / .2)):
                for j_ in range(int((h - P0 - .3) / .2)):
                    uu, vv = .14 + i_ * .2, P0 + .2 + j_ * .2
                    f.box("metal", uu, uu + .12, vv, vv + .12, .02, .03, lin(60, 58, 54), .7)
            f.box("cwood", L * .62, L - .07, P0 + .13, h - .08, 0, .03, lin(255, 255, 255), .8)
        elif kind == "arched":                                    # wood double gate under a black iron arch
            f.box("cwood", .07, L - .07, P0 + .13, h - .3, 0, .03, lin(230, 220, 210), .8)
            for k in range(14):
                t0, t1 = math.pi * k / 14, math.pi * (k + 1) / 14
                f.rod("metal", (L / 2 - L / 2 * math.cos(t0), h - .3 + .45 * math.sin(t0), .03), (L / 2 - L / 2 * math.cos(t1), h - .3 + .45 * math.sin(t1), .03), .02, blk, .8)
            for k in range(1, 12):
                uu = L * k / 12
                f.rod("metal", (uu, h - .3, .03), (uu, h - .3 + .45 * math.sin(math.pi * uu / L), .03), .01, blk, .8)
            f.box("metal", L / 2 - .02, L / 2 + .02, P0 + .13, h - .3, .03, .05, blk, .8)
        elif kind == "teal":                                      # old painted steel panel gate, flaking teal
            tc = lin(*rng.choice(((96, 150, 150), (110, 160, 156), (80, 120, 130))))
            f.box("metal", .07, L - .07, P0 + .13, h - .4, 0, .025, tc, .35)
            for k in range(int(L / .9)):
                uu = .25 + k * .9
                f.box("metal", uu, uu + .6, P0 + .45, h - .7, .025, .045, tc, .35)
            u = .1
            while u < L - .08:
                f.box("metal", u - .01, u + .01, h - .4, h - .08, 0, .02, tc, .35)
                u += .1
        else:                                                     # 1980s ornamental: bars, painted, scrolls, rust
            pc = lin(*rng.choice(((40, 70, 58), (30, 30, 34), (110, 40, 34), (220, 216, 204))))
            u = .12
            while u < L - .1:
                f.box("metal", u - .012, u + .012, P0 + .13, h - .1, .005, .02, pc, .55)
                u += .14
            f.box("metal", .07, L - .07, P0 + .13, P0 + .9, 0, .02, pc, .5)
            nring = max(2, int(L / .6))
            for k in range(nring):
                cu, cv, r = .3 + k * (L - .6) / max(nring - 1, 1), h - .45, .2
                for j in range(10):
                    t0, t1 = 2 * math.pi * j / 10, 2 * math.pi * (j + 1) / 10
                    f.rod("metal", (cu + r * math.cos(t0), cv + r * math.sin(t0), .03), (cu + r * math.cos(t1), cv + r * math.sin(t1), .03), .01, pc, .5)
        if L > 2.5:
            f.box("metal", L / 2 - .02, L / 2 + .02, P0 + .05, h, 0, .035, blk, .8)


# ------------------------------------------------------------------ plot pieces
def boundary(m, pf, st, rng, W, D, gate_u, left=True, right=False, extension=None):
    """front wall with car gate [gate_u, gate_u + 5] and a 1.1 m pedestrian gate, side and back walls"""
    bw, bc, a = st["bwall"], st["bwcol"], st["a"]
    g0, g1 = gate_u, gate_u + 5.0
    pu0 = g1 + .95 if gate_u < W / 2 else g0 - 2.05
    pu1 = pu0 + 1.1
    cuts = sorted([(g0 - .25, g1 + .25), (pu0 - .2, pu1 + .2)])
    x = 0
    runs = []
    for c0, c1 in cuts:
        if c0 > x:
            runs.append((x, c0))
        x = max(x, c1)
    if x < W:
        runs.append((x, W))
    for u0, u1 in runs:
        pf.box(m, bw, u0, u1, 0, WALL_T, 0, WALL_H, bc, a, sides="front back")
        pf.box(m, "concrete", u0 - .02, u1 + .02, -.04, WALL_T + .04, WALL_H, WALL_H + .07, lin(200, 196, 188), a * .8)
        f = pf.face(m, "front", u0, u1, 0, WALL_T)
        f.box(bw, 0, f.L, -.05, .35, 0, .04, tuple(c * .8 for c in bc), a * .6)                      # damp plinth band
    pil = sorted({(round(u0, 3), round(u0 + .5, 3)) for u0 in (g0 - .75, g1 + .25, pu0 - .7, pu1 + .2)})
    for uu0, uu1 in pil:                                                                               # gate pillars
        pf.box(m, bw, uu0, uu1, -.12, WALL_T + .12, 0, WALL_H + .35, bc, a)
        pf.box(m, "concrete", uu0 - .05, uu1 + .05, -.17, WALL_T + .17, WALL_H + .35, WALL_H + .45, lin(210, 206, 198), a * .8)
        if rng.random() < .7:                                                                          # pillar lamp
            uc = (uu0 + uu1) / 2
            pf.box(m, "metal", uc - .12, uc + .12, .05 - .12, .05 + .12, WALL_H + .45, WALL_H + .5, lin(30, 30, 30), .8)
            pf.box(m, "glow", uc - .09, uc + .09, .05 - .09, .05 + .09, WALL_H + .5, WALL_H + .78, lin(250, 236, 200), 1)
            pf.box(m, "metal", uc - .12, uc + .12, .05 - .12, .05 + .12, WALL_H + .78, WALL_H + .82, lin(30, 30, 30), .8)
    gate(m, pf, st["gate"], g0, g1, WALL_H - .05, rng)
    gate(m, pf, st["gate"], pu0, pu1, WALL_H - .15, rng)
    # number plaque, electricity meter, gas riser on the outside face
    f = pf.face(m, "front", 0, W, 0, WALL_T)
    pu = pu1 + .45
    plq = lin(*rng.choice(((190, 160, 80), (230, 228, 220), (40, 40, 40))))
    f.box("metal", pu - .2, pu + .2, 1.6, 1.85, .12, .14, plq, .8)
    mu = rng.choice([r for r in runs if r[1] - r[0] > 1.2] or [(0, 1.2)])
    mu = rng.uniform(mu[0] + .3, mu[1] - .9)
    f.box("metal", mu, mu + .55, 1.1, 1.75, 0, .2, lin(170, 172, 168), .45)
    f.box("metal", mu + .05, mu + .5, 1.45, 1.6, .2, .205, lin(30, 34, 36), .6)
    f.rod("metal", (mu + .27, 1.1, .1), (mu + .27, P0 - .1, .1), .025, lin(60, 60, 60), .5)
    gu = mu + .8
    f.rod("metal", (gu, P0, .08), (gu, 1.0, .08), .03, lin(220, 180, 40), .5)
    f.box("metal", gu - .18, gu + .18, .95, 1.35, .02, .22, lin(200, 200, 196), .5)
    # what stands on top of the wall
    ext = extension or rng.choice(("none", "none", "none", "grille", "wire", "spikes", "glass")) if st["name"].startswith(("modern", "stone")) \
        else extension or rng.choice(("none", "grille", "wire", "wire", "spikes"))
    for u0, u1 in runs:
        if u1 - u0 < .5:
            continue
        top = WALL_H + .07
        if ext == "grille":
            u = u0 + .08
            while u < u1 - .05:
                pf.box(m, "metal", u - .012, u + .012, .1, .13, top, top + .7, lin(26, 26, 28), .7, sides="front back left right")
                u += .14
            pf.box(m, "metal", u0, u1, .09, .14, top + .66, top + .72, lin(26, 26, 28), .7)
        elif ext == "spikes":
            u = u0 + .1
            while u < u1 - .05:
                a_ = pf.P(u, .11, top)
                tube(m, "metal", a_, a_ + UP * .32, .012, .002, lin(30, 30, 30), .6, pf.seed, 3)
                u += .15
            pf.box(m, "metal", u0, u1, .09, .13, top, top + .04, lin(30, 30, 30), .6)
        elif ext == "wire":                                                    # razor-wire coil on brackets
            for u in np.arange(u0 + .2, u1, 2.2):
                a_ = pf.P(u, .11, top)
                tube(m, "metal", a_, a_ + UP * .5, .012, .012, lin(60, 60, 58), .6, pf.seed, 3)
            pts = []
            for k in range(int((u1 - u0) / .018)):
                u, th = u0 + k * .018, k * .018 / .22 * 2 * math.pi
                pts.append(pf.P(u, .11 + .21 * math.cos(th), top + .32 + .21 * math.sin(th)))
            for p, q in zip(pts[:-1], pts[1:]):
                tube(m, "metal", p, q, .006, .006, lin(150, 150, 146), .6, pf.seed, 3)
        elif ext == "glass":
            pf.box(m, "glass", u0 + .05, u1 - .05, .1, .12, top, top + .6, (1, 1, 1), 1)
            pf.box(m, "metal", u0, u1, .08, .14, top + .58, top + .63, lin(30, 30, 30), .8)
    # side walls (inner shared walls) and back wall
    sc = lin(206, 200, 188)
    if left:
        pf.box(m, "plasterold", -WALL_T / 2, WALL_T / 2, WALL_T, D, 0, WALL_H + .1, sc, .6, sides="left right back")
    if right:
        pf.box(m, "plasterold", W - WALL_T / 2, W + WALL_T / 2, WALL_T, D, 0, WALL_H + .1, sc, .6, sides="left right back")
    pf.box(m, "plasterold", 0, W, D - WALL_T, D, 0, WALL_H + .1, sc, .6, sides="front back")
    return runs, (g0, g1), (pu0, pu1)


def guard_room(m, pf, u0, rng, col):
    u1, v0, v1 = u0 + 2.0, WALL_T + .05, WALL_T + 2.2
    f = pf.face(m, "back", u0, u1, v0, v1)
    pf.box(m, "plaster", u0, u1, v0, v1, P0, 2.75, col, .55, sides="front left right")
    f.wall("plaster", 0, f.L, P0, 2.75, [(.4, 1.3, P0, P0 + 2.1, 0)], col, 0, .55)
    f.rect("wood", .4, 1.3, P0, P0 + 2.1, -.18, lin(70, 84, 90), .6)
    s = pf.face(m, "right" if rng.random() < .5 else "left", u0, u1, v0, v1)
    s.rect("glass", .6, 1.5, 1.3, 2.1, .01, (1, 1, 1), 1)
    pf.box(m, "concrete", u0 - .15, u1 + .15, v0 - .15, v1 + .15, 2.75, 2.9, lin(190, 186, 176), .5)
    c = pf.P(u0 + 1.0, v1 + .6, P0)                                              # white plastic chair outside
    q = Frame(m, (c[0], c[2]), (c[0] + pf.t[0] * .45, c[2] + pf.t[1] * .45), pf.n, pf.seed)
    q.box("plastic", 0, .45, P0 + .42, P0 + .46, -.45, 0, lin(236, 236, 232), .7)
    q.box("plastic", 0, .45, P0 + .46, P0 + .9, -.47, -.43, lin(236, 236, 232), .7)
    for du, dw in ((.02, -.43), (.4, -.43), (.02, -.04), (.4, -.04)):
        q.box("plastic", du, du + .03, P0, P0 + .42, dw, dw + .03, lin(236, 236, 232), .7)


def cards(m, rng, sample, centre, n, size, mat="foliage", col=(1, 1, 1), a=.8):
    """n leaf cards (one spray of leaf.png each) at sample() points, shaded as if the clump were a ball around centre"""
    for _ in range(n):
        c = sample()
        if c is None:
            continue
        d = np.array([rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1)])
        d /= np.linalg.norm(d) + 1e-9
        e1 = np.cross(d, UP if abs(d[1]) < .9 else np.array([1.0, 0, 0]))
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(d, e1)
        s_ = size * rng.uniform(.75, 1.25)
        h = rng.choice((0.0, .5))
        p = [c - e1 * s_ / 2 - e2 * s_ / 2, c + e1 * s_ / 2 - e2 * s_ / 2, c + e1 * s_ / 2 + e2 * s_ / 2, c - e1 * s_ / 2 + e2 * s_ / 2]
        nn = c - centre
        nn = nn / (np.linalg.norm(nn) + 1e-9) * .8 + UP * .2
        cc = tuple(min(1, x * rng.uniform(.85, 1.15)) for x in col)
        m.quad(mat, p, nn / np.linalg.norm(nn), [(h, 1), (h + .5, 1), (h + .5, 0), (h, 0)], cc, a, 0.0)


def hedge(m, pf, u0, u1, v, h, rng, flower=0.0):
    """clipped conocarpus hedge behind the wall, sometimes bougainvillea spilling over it"""
    u = u0
    while u < u1 - .2:
        w = rng.uniform(.8, 1.4)
        ue = min(u + w, u1)
        top = h + rng.uniform(-.2, .2)
        dv = rng.uniform(.7, 1.0)
        ctr = pf.P((u + ue) / 2, v + dv / 2, (P0 + top) / 2)
        smp = lambda: pf.P(rng.uniform(u, ue), rng.uniform(v + .05, v + dv), rng.uniform(P0 + .4, top))
        cards(m, rng, smp, ctr, int((ue - u) * dv * (top - P0) * 22), .6, "conoc", lin(200, 210, 190))
        if rng.random() < flower:                                    # bougainvillea: magenta mass over the wall top
            uu = rng.uniform(u, max(u, ue - .9))
            c2 = pf.P(uu + .5, .2, WALL_H)
            smp2 = lambda: pf.P(rng.uniform(uu, uu + 1.2), rng.uniform(-.45, v + .6), rng.uniform(WALL_H - 1.1 if rng.random() < .5 else WALL_H - .2, top + .35))
            cards(m, rng, smp2, c2, 60, .55, "bougain", lin(255, 255, 255), .9)
        u += w * rng.uniform(.8, .95)


def roof_stuff(m, pf, rng, hu0, hu1, hv0, hv1, top):
    # stair tower (mumty) at the back
    mu0, mv0 = hu0 + .8, hv1 - 4.6
    mu1, mv1 = mu0 + 3.0, mv0 + 3.6
    pf.box(m, "plaster", mu0, mu1, mv0, mv1, top, top + 2.7, lin(226, 222, 212), .55)
    pf.face(m, "front", mu0, mu1, mv0, mv1).rect("wood", .9, 1.8, top, top + 2.1, .02, lin(64, 70, 74), .6)
    pf.box(m, "concrete", mu0 - .15, mu1 + .15, mv0 - .15, mv1 + .15, top + 2.7, top + 2.85, lin(180, 176, 168), .5)
    t2 = top + 2.85
    for k in range(rng.randint(2, 3)):                                             # water tanks on the stair-tower roof
        c = pf.P(mu0 + .7 + k * .95, mv0 + 1.8, t2)
        r, h = rng.uniform(.38, .5), rng.uniform(1.0, 1.3)
        tc = lin(*rng.choice(((30, 30, 32), (30, 30, 32), (44, 86, 150), (210, 206, 196))))
        tube(m, "metal", c, c + UP * h * .88, r, r, tc, .7, pf.seed, 14)
        tube(m, "metal", c + UP * h * .88, c + UP * h, r, r * .35, tc, .7, pf.seed, 14, True)
        tube(m, "metal", c + UP * h * .6, c + UP * h * .6 + np.array([pf.n[0], 0, pf.n[1]]) * 1.2 - UP * h * .5, .02, .02, lin(220, 220, 216), .6, pf.seed, 4)
    if rng.random() < .65:                                                         # solar panels on a steel frame
        rows = rng.randint(1, 2)
        cols = int((hu1 - hu0 - 1.4) / 1.1)
        for r in range(rows):
            v0 = hv0 + 1.6 + r * 2.6
            for c in range(cols):
                u0 = hu0 + .7 + c * 1.1
                y0, y1 = top + .6, top + 1.25
                p = [pf.P(u0, v0 + 2.0, y1), pf.P(u0 + 1.04, v0 + 2.0, y1), pf.P(u0 + 1.04, v0, y0), pf.P(u0, v0, y0)]
                nn = np.cross(p[1] - p[0], p[3] - p[0])
                nn = nn / np.linalg.norm(nn)
                if nn[1] < 0:
                    nn = -nn
                m.quad("solar", p, nn, [(0, 0), (1, 0), (1, 2), (0, 2)], lin(20, 28, 48), 1, pf.seed)
                m.quad("metal", [q - UP * .04 for q in p][::-1], -nn, [(0, 0)] * 4, lin(160, 160, 156), .7, pf.seed)
            for c in range(0, cols + 1, 2):
                u0 = hu0 + .7 + c * 1.1
                for vv, yy in ((v0 + .1, top + .6), (v0 + 1.9, top + 1.2)):
                    tube(m, "metal", pf.P(u0, vv, top), pf.P(u0, vv, yy), .025, .025, lin(150, 150, 146), .6, pf.seed, 4)
    if rng.random() < .5:                                                          # dish
        q = pf.P(hu1 - 1.2, hv1 - 1.5, top)
        tube(m, "metal", q, q + UP * .9, .03, .03, (.2, .2, .2), .7, pf.seed, 5)
        ax = np.array([*(-pf.n * .5 + pf.t * .3)[:1], .6, *(-pf.n * .5 + pf.t * .3)[1:]])
        ax /= np.linalg.norm(ax)
        tube(m, "metal", q + UP * .95, q + UP * .95 + ax * .15, .08, .55, (.55, .55, .53), .6, pf.seed, 14)


# ------------------------------------------------------------------ the house
def house(m, pf, st, rng, hu0, hu1, hv0, hv1, porch_side):
    """2 storeys + parapet. porch_side = 'left' or 'right' (where the car gate is). Returns roof height."""
    a, fr = st["a"], st["frame"]
    F1, F2 = PL + FH, PL + 2 * FH
    W = hu1 - hu0
    # plinth and steps
    pf.box(m, "concrete", hu0 - .12, hu1 + .12, hv0 - .12, hv1 + .12, P0 - .05, PL, lin(196, 190, 178), a * .8)
    # sides and back: plain walls with small windows, AC units
    for side in ("left", "right", "back"):
        f = pf.face(m, side, hu0, hu1, hv0, hv1)
        L = f.L
        for y0, y1, mat, col in ((PL, F1, st["base"] if side != "back" else st["wall"], st["bcol"] if side != "back" else st["wcol"]), (F1, F2, st["wall"], st["wcol"])):
            holes = []
            for c in (L * .25, L * .62):
                if rng.random() < .8:
                    w = rng.choice((.9, 1.2, 1.5))
                    holes.append((c - w / 2, c + w / 2, y0 + 1.0, y0 + 2.3, "win"))
            openings(f, mat, col, a, 0, L, y0, y1, holes, fr, rng, st["grille"])
            if st["chajja"]:
                for h in holes:
                    chajja(f, h[0], h[1], h[3], st["chajja"] * .7, col, a * .8)
            if rng.random() < .55 and holes:
                K.ac_unit(f, rng, holes[0][1] + .7, y0 + .5, 0)
        f.box("concrete", 0, L, F1 - .12, F1 + .12, 0, .06, st["wcol"], a * .8)             # floor band
    # ---- front
    f = pf.face(m, "front", hu0, hu1, hv0, hv1)
    L = f.L
    pl = porch_side == "left"
    pu0, pu1 = (0, min(5.6, L * .5)) if pl else (L - min(5.6, L * .5), L)      # porch span (u in the face frame)
    du0, du1 = (pu1 + .6, pu1 + 1.85) if pl else (pu0 - 1.85, pu0 - .6)          # front door next to the porch
    # ground floor
    hol = [(du0, du1, PL, PL + 2.45, "door")]
    wu = (du1 + .6, min(du1 + 2.6, L - .5)) if pl else (max(.5, du0 - 2.6), du0 - .6)
    if wu[1] - wu[0] > .8:
        hol.append((wu[0], wu[1], PL + .9, PL + 2.5, "win"))
    if pu1 - pu0 > 3:
        hol.append((pu0 + 1.0, pu1 - 1.0, PL + .9, PL + 2.5, "glass" if st["name"].startswith("modern") else "win"))
    openings(f, st["base"], st["bcol"], a, 0, L, PL, F1, sorted(hol), fr, rng, st["grille"])
    for s_ in range(3):                                                              # steps up to the door
        f.box("concrete", du0 - .3, du1 + .3, P0 + s_ * .2 - .05, P0 + (s_ + 1) * .2, .12 + (2 - s_) * .3, .42 + (2 - s_) * .3, lin(206, 200, 188), .7)
    # first floor
    if st["cantilever"]:                                                             # V1: a glass box pushed out over the porch
        cu0, cu1 = pu0, pu1
        rest = [(0, cu0), (cu1, L)]
        for r0, r1 in rest:
            if r1 - r0 < .3:
                continue
            hs = [(r0 + .5, r1 - .5, F1 + .9, F1 + 2.4, "win")] if r1 - r0 > 2 else []
            openings(f, st["accent"] if rng.random() < .5 else st["wall"], st["acol"] if rng.random() < .5 else st["wcol"], a, r0, r1, F1, F2, hs, fr, rng)
        dep = 2.6
        f.rect(st["wall"], cu0, cu1, F1, F2, 0, st["wcol"], a)                                               # inside of the box
        f.box(st["wall"], cu0, cu1, F2, F2 + .3, 0, dep, st["wcol"], a)                                      # roof slab of the box
        f.box(st["wall"], cu0, cu1, F1 - .1, F1 + .2, 0, dep, st["wcol"], a)                                 # floor slab = porch roof
        f.box(st["wall"], cu0, cu0 + .2, F1 + .2, F2, 0, dep, st["wcol"], a)
        f.box(st["wall"], cu1 - .2, cu1, F1 + .2, F2, 0, dep, st["wcol"], a)
        g = Frame(f.m, f.P(cu0 + .2, 0, dep)[[0, 2]], f.P(cu1 - .2, 0, dep)[[0, 2]], f.n[[0, 2]], f.seed)
        g.wall(st["wall"], 0, g.L, F1 + .2, F2, [(.25, g.L * .62, F1 + .35, F2 - .25, 0)], st["wcol"], 0, a)
        fill(g, .25, g.L * .62, F1 + .35, F2 - .25, "glass", fr, rng)
        g.box("cwood", g.L * .66, g.L, F1 + .35, F2 - .25, 0, .05, lin(255, 255, 255), .85)                     # wood-look cladding
        for k in range(4):                                                            # fins on the main wall
            uu = (cu1 + .4 + k * .45) if pl else (cu0 - .5 - k * .45)
            if 0 < uu < L - .1:
                f.box(st["accent"], uu, uu + .12, F1, F2 + .3, 0, .45, st["acol"], a)
        f.box("metal", cu0 + .2, cu0 + .35, P0, F1 - .1, dep - .5, dep - .35, lin(30, 30, 32), .8)          # one slim steel post
    else:
        n = 3 if L > 9 else 2
        hs = []
        for k in range(n):
            c = L * (k + .5) / n
            if st["balcony"] and k == (n - 1 if pl else 0):
                hs.append((c - 1.3, c + 1.3, F1 + .15, F1 + 2.6, "glass"))
            else:
                hs.append((c - .75, c + .75, F1 + .9, F1 + 2.4, "win"))
        openings(f, st["wall"], st["wcol"], a, 0, L, F1, F2, hs, fr, rng, st["grille"])
        for h in hs:
            if st["chajja"]:
                chajja(f, h[0], h[1], h[3], st["chajja"], st["wcol"], a * .85)
        if st["balcony"]:                                                            # V2: slab + glass railing over the porch
            h = hs[-1 if pl else 0]
            b0, b1 = h[0] - .6, h[1] + .6
            f.box("concrete", b0, b1, F1 - .2, F1 + .05, 0, 1.3, st["wcol"], a)
            f.box("glass", b0 + .05, b1 - .05, F1 + .05, F1 + 1.05, 1.22, 1.24, (1, 1, 1), 1)
            f.box("metal", b0, b1, F1 + 1.02, F1 + 1.08, 1.18, 1.28, lin(30, 30, 30), .8)
        if st["jaali"]:                                                              # V3: breeze-block screen on the stair side
            ju0 = L - 1.6 if pl else .3
            f.box("cjaali", ju0, ju0 + 1.2, F1 + .15, F2 - .1, .02, .2, lin(255, 255, 255), a)
    # porch slab on columns (V1's box is the porch roof)
    if not st["cantilever"]:
        f.box("concrete", pu0, pu1, F1 - .25, F1 + .05, 0, 4.8, st["wcol"], a, top=True, bottom=True)
        for cu in (pu0 + .15, pu1 - .45):
            f.box(st["base"], cu, cu + .3, PL - .3, F1 - .25, 4.4, 4.7, st["bcol"], a)
    f.box("concrete", 0, L, F1 - .12, F1 + .12, 0, .08, st["wcol"], a * .8)                       # floor band
    # roof slab, parapet, coping
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2, lin(190, 184, 172), .5)
    ph = 1.0
    for si, side in enumerate(("front", "back", "left", "right")):
        f = pf.face(m, side, hu0, hu1, hv0, hv1)
        e_ = si * .003
        if st["parapet"] == "glass" and side == "front":
            f.box(st["wall"], 0, f.L, F2, F2 + .3, -.2, 0, st["wcol"], a, back=True)
            f.box("glass", 0, f.L, F2 + .3, F2 + 1.1, -.12, -.1, (1, 1, 1), 1)
            f.box("metal", 0, f.L, F2 + 1.05, F2 + 1.1, -.15, -.07, lin(30, 30, 30), .8)
            continue
        f.box(st["wall"], 0, f.L, F2, F2 + ph + e_, -.2, 0, st["wcol"], a, back=True)
        cap = (lin(34, 34, 36), "metal") if st["parapet"] == "cap" else (lin(210, 206, 196), "concrete")
        f.box(cap[1], -.05, f.L + .05, F2 + ph + e_, F2 + ph + .06 + e_, -.25, .05, cap[0], a)
    roof_stuff(m, pf, rng, hu0, hu1, hv0, hv1, F2)
    # rain-water pipes down the corners, with the stain they leave
    pc = lin(*rng.choice(((150, 150, 146), (200, 198, 190), (60, 60, 60))))
    for side, uu in (("front", .25), ("left", .3), ("right", .3), ("back", .3)):
        if rng.random() < (.8 if side == "front" else .5):
            f = pf.face(m, side, hu0, hu1, hv0, hv1)
            uu = uu if rng.random() < .5 else f.L - uu
            f.rod("plastic", (uu, F2 + .7, .32), (uu, F2 + .7, .08), .045, pc, .6)
            f.rod("plastic", (uu, F2 + .7, .08), (uu, P0 + .25, .08), .045, pc, .6)
            for vv in np.arange(PL + 1.2, F2, 1.6):
                f.box("metal", uu - .06, uu + .06, vv, vv + .04, 0, .12, lin(90, 90, 88), .5)
            K.decal(f, rng, rng.randint(0, 12), uu, P0 + .1, .9, rng.uniform(1.2, 2.2), a=.8)
    for side in ("front", "left", "right"):                                         # streaks under the parapet
        f = pf.face(m, side, hu0, hu1, hv0, hv1)
        for _ in range(rng.randint(1, 3) if st["a"] < .7 else rng.randint(0, 1)):
            K.decal(f, rng, rng.randint(0, 12), rng.uniform(.8, f.L - .8), F2 - rng.uniform(1.2, 2.4), rng.uniform(.8, 1.6), rng.uniform(1.2, 2.4))
    return F2 + ph


def building_site(m, pf, rng, W, D):
    """concrete frame behind a blue sheet fence"""
    sh = lin(*rng.choice(((40, 90, 160), (50, 120, 70))))
    for u0 in np.arange(0, W, 1.2):
        pf.box(m, "fabric", u0, min(u0 + 1.2, W), .05, .08, P0, 2.4, sh, .5, sides="front back")
        pf.box(m, "wood", u0, u0 + .08, .08, .16, P0, 2.5, lin(110, 90, 66), .5)
    cv = lin(170, 166, 158)
    us, vs = np.linspace(1.4, W - 1.4, 3), np.linspace(7, D - 4, 4)
    for u in us:
        for v in vs:
            pf.box(m, "concrete", u - .18, u + .18, v - .18, v + .18, P0, 6.9, cv, .5)
            for du in (-.1, .1):
                for dv in (-.1, .1):
                    a_ = pf.P(u + du, v + dv, 6.9)
                    tube(m, "metal", a_, a_ + UP * rng.uniform(.6, 1.1), .008, .008, lin(90, 60, 40), .4, pf.seed, 3)
    for y in (3.4, 6.7):
        pf.box(m, "concrete", us[0] - .5, us[-1] + .5, vs[0] - .5, vs[-1] + .5, y, y + .22, cv, .45, bottom=True)
    for _ in range(3):                                                                # sand and brick heaps
        u, v = rng.uniform(1, W - 2), rng.uniform(2, 5.5)
        pf.box(m, "dust", u, u + rng.uniform(1, 1.8), v, v + rng.uniform(.8, 1.4), P0, P0 + rng.uniform(.3, .6), lin(196, 172, 132), .6)
    u = rng.uniform(1, W - 3)
    pf.box(m, "concrete", u, u + 1.6, 3, 3.8, P0, P0 + .7, lin(170, 84, 60), .6)


def empty_plot(m, pf, rng, W, D):
    for _ in range(9):
        u, v = rng.uniform(.5, W - 1.5), rng.uniform(1, D - 2)
        w, d, h = rng.uniform(.4, 1.6), rng.uniform(.4, 1.4), rng.uniform(.1, .45)
        pf.box(m, "concrete" if rng.random() < .4 else "dust", u, u + w, v, v + d, 0, P0 + h, lin(*rng.choice(((190, 170, 136), (150, 146, 140), (170, 90, 66)))), .5)
    pf.box(m, "plasterold", 0, W, D - WALL_T, D, 0, WALL_H + .1, lin(206, 200, 188), .5, sides="front back")
    for u in (W * .3, W * .7):                                                        # blank sale board on two poles
        tube(m, "metal", pf.P(u, 1.2, 0), pf.P(u, 1.2, 2.6), .04, .04, lin(60, 60, 60), .5, pf.seed, 4)
    pf.box(m, "paint", W * .3 - .2, W * .7 + .2, 1.15, 1.2, 1.6, 2.6, lin(236, 232, 222), .5, sides="front back")
