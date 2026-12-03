"""Kit pieces for the street-dressing layer (roads). Mesh space (like the facade units): x = forward / towards the
traffic it faces, y = up, z = sideways; pivot on the ground (y = 0 is the surface the piece stands on).
Materials are the kit names (MI_Hero_* in Unreal) plus asphalt / marking / signs from the city set.
  tools/.venv/bin/python tools/city/dress_kit.py   -> build/city/dress/meshes/DK_*.glb + kit.json (triangles)"""
import json
import math
import random
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "hero"), str(ROOT / "tools" / "unreal")]
import kit as K  # noqa: E402
from kit import lin  # noqa: E402
import export_for_unreal as E  # noqa: E402
OUT = ROOT / "build" / "city" / "dress" / "meshes"
UP = np.array([0.0, 1, 0])
X, Z = np.array([1.0, 0, 0]), np.array([0.0, 0, 1])
IRON, STEEL, CONC = lin(38, 37, 36), lin(120, 122, 124), lin(176, 172, 164)
YEL, BLK, WHT, RED, BLU, GRN = lin(214, 170, 40), lin(30, 30, 30), lin(236, 236, 230), lin(178, 34, 30), lin(30, 70, 150), lin(30, 110, 60)


def tube(m, mat, a, b, r0, r1, col, cl=.8, segs=8, cap=True):
    K.tube(m, mat, np.asarray(a, float), np.asarray(b, float), r0, r1, col, cl, 0.0, segs, cap)


def box(m, mat, c, size, col, cl=.8, top=True, bottom=False):
    """axis box: centre (x, y0 bottom, z), size (dx, dy, dz)"""
    x, y0, z = c
    dx, dy, dz = size
    f = K.Frame(m, (x - dx / 2, z + dz / 2), (x + dx / 2, z + dz / 2), (0, 1), 0.0)   # u along +x, w = +z
    f.box(mat, 0, dx, y0, y0 + dy, -dz, 0, col, cl, back=True, top=top, bottom=bottom)


def flat(m, mat, pts, y, col, cl=.8, up=True):
    """polygon (x, z) at height y, fan triangulated (convex only)"""
    P = [np.array([p[0], y, p[1]]) for p in pts]
    n = UP if up else -UP
    for i in range(1, len(P) - 1):
        m.tri(mat, [P[0], P[i], P[i + 1]], n, [(P[0][0], P[0][2]), (P[i][0], P[i][2]), (P[i + 1][0], P[i + 1][2])], col, cl)


def disc(m, mat, r, y, col, segs=20, cl=.8):
    flat(m, mat, [(r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs)) for k in range(segs)], y, col, cl)


def ring(m, mat, r0, r1, y, col, segs=20, cl=.8, plane="xz", c=(0, 0, 0), axis=None):
    """flat ring; plane 'xz' (lying) or 'zy' (standing, facing +x) around centre c"""
    for k in range(segs):
        a0, a1 = 2 * math.pi * k / segs, 2 * math.pi * (k + 1) / segs
        q = [(r0, a0), (r1, a0), (r1, a1), (r0, a1)]
        if plane == "xz":
            P = [np.array([c[0] + r * math.cos(a), y, c[2] + r * math.sin(a)]) for r, a in q]
            m.quad(mat, P, UP, [(p[0], p[2]) for p in P], col, cl)
        else:
            P = [np.array([c[0] + y, c[1] + r * math.sin(a), c[2] + r * math.cos(a)]) for r, a in q]
            m.quad(mat, P, X, [(p[2], -p[1]) for p in P], col, cl)


def plate(m, mat, z0, z1, y0, y1, x, col, cl=.85, uv=None, n=X):
    """upright rectangle facing +x (or -x) at depth x"""
    P = [np.array([x, y0, z0]), np.array([x, y0, z1]), np.array([x, y1, z1]), np.array([x, y1, z0])]
    m.quad(mat, P if n[0] > 0 else P[::-1], n, uv or [(z0, -y0), (z1, -y0), (z1, -y1), (z0, -y1)] if n[0] > 0 else
           (uv[::-1] if uv else [(z1, -y0), (z0, -y0), (z0, -y1), (z1, -y1)]), col, cl)


def sign_uv(i):
    """UVs of shop-sign artwork i (signs atlas: 4 columns x 16 rows of 4:1 boards)"""
    c, r = i % 4, (i // 4) % 16
    u0, u1, v0, v1 = c / 4 + .003, (c + 1) / 4 - .003, r / 16 + .003, (r + 1) / 16 - .003
    return [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]


# ------------------------------------------------------------------ pieces
def manhole():
    m = K.Mesh()
    disc(m, "metal", .34, .012, IRON, 24, .45)
    ring(m, "concrete", .34, .46, .006, lin(120, 116, 108), 24, .4)
    for k in range(8):                                            # cast ribs
        a = math.pi * k / 8
        d = np.array([math.cos(a), 0, math.sin(a)])
        p0, p1 = -d * .3 + UP * .012, d * .3 + UP * .012
        w = np.array([-d[2], 0, d[0]]) * .012
        m.quad("metal", [p0 - w, p1 - w, p1 + w + UP * .006, p0 + w + UP * .006], UP, [(0, 0), (1, 0), (1, .1), (0, .1)], lin(60, 58, 55), .5)
    return m


def grate():
    m = K.Mesh()
    box(m, "concrete", (0, 0, 0), (.62, .02, 1.0), lin(130, 126, 118), .4)
    for k in range(9):
        z = -.4 + k * .1
        box(m, "metal", (0, .02, z), (.46, .012, .03), IRON, .4)
    return m


def breaker(width):
    """speed hump across a road of this width: 0.9 m long (x), 7 cm high, yellow / black stripes"""
    m = K.Mesh()
    xs = np.linspace(-.45, .45, 7)
    ys = .07 * (np.cos(xs / .45 * math.pi) * .5 + .5)
    nz = max(2, int(round(width / .6)))
    zs = np.linspace(-width / 2, width / 2, nz + 1)
    for k in range(nz):
        col = YEL if k % 2 == 0 else BLK
        for i in range(len(xs) - 1):
            P = [np.array([xs[i], ys[i], zs[k]]), np.array([xs[i + 1], ys[i + 1], zs[k]]),
                 np.array([xs[i + 1], ys[i + 1], zs[k + 1]]), np.array([xs[i], ys[i], zs[k + 1]])]
            m.quad("marking", P, UP, [(p[0], p[2]) for p in P], col, .7)
    for z in (zs[0], zs[-1]):                                     # end faces
        for i in range(len(xs) - 1):
            P = [np.array([xs[i], 0, z]), np.array([xs[i + 1], 0, z]), np.array([xs[i + 1], ys[i + 1], z]), np.array([xs[i], ys[i], z])]
            m.quad("marking", P, Z * np.sign(z), [(p[0], p[1]) for p in P], BLK, .6)
    return m


def jersey(painted):
    """3 m concrete barrier (along z), F-shape profile 0.8 m"""
    m = K.Mesh()
    prof = [(-.3, 0), (-.29, .08), (-.2, .26), (-.08, .8), (.08, .8), (.2, .26), (.29, .08), (.3, 0)]
    L = 2.96
    for (x0, y0), (x1, y1) in zip(prof[:-1], prof[1:]):
        n = np.array([y1 - y0, -(x1 - x0), 0.0]) * -1
        n = n / max(np.linalg.norm(n), 1e-9)
        if n[1] < 0:
            n = -n
        seg = 3 if painted else 1
        for k in range(seg):
            za, zb = -L / 2 + L * k / seg, -L / 2 + L * (k + 1) / seg
            mat, col = ("marking", YEL if k % 2 == 0 else BLK) if painted and y1 > .2 and y0 > .2 else ("concrete", CONC)
            P = [np.array([x0, y0, za]), np.array([x1, y1, za]), np.array([x1, y1, zb]), np.array([x0, y0, zb])]
            m.quad(mat, P, n, [(za, -y0 - abs(x0)), (za, -y1 - abs(x1)), (zb, -y1 - abs(x1)), (zb, -y0 - abs(x0))], col, .55)
    for z, s in ((-L / 2, -1), (L / 2, 1)):
        P = [np.array([x, y, z]) for x, y in prof]
        for i in range(1, len(P) - 1):
            m.tri("concrete", [P[0], P[i], P[i + 1]], Z * s, [(p[0], -p[1]) for p in (P[0], P[i], P[i + 1])], CONC, .5)
    return m


def signal(arm):
    """signal post (3.4 m, head facing +x); arm: 6 m pole with a 4.5 m arm over the road along -z and a second head"""
    m = K.Mesh()
    H = 6.0 if arm else 3.4
    tube(m, "metal", (0, 0, 0), (0, H, 0), .07, .06, lin(70, 72, 70), .6)
    for k in range(4):                                            # yellow / black base
        tube(m, "metal", (0, .3 * k, 0), (0, .3 * k + .3, 0), .075, .075, YEL if k % 2 == 0 else BLK, .6, 8, False)
    def head(c):
        cx, cy, cz = c
        box(m, "metal", (cx + .12, cy - .5, cz), (.22, 1.0, .32), lin(36, 36, 34), .6, bottom=True)
        plate(m, "metal", cz - .3, cz + .3, cy - .62, cy + .62, cx + .235, YEL, .7)
        for k, col in enumerate((lin(120, 20, 16), lin(130, 96, 10), lin(14, 90, 40))):
            y = cy + .3 - k * .3
            disc_m = K.Mesh()
            for s in range(12):
                a0, a1 = 2 * math.pi * s / 12, 2 * math.pi * (s + 1) / 12
                P = [np.array([cx + .245, y, cz]), np.array([cx + .245, y + .11 * math.sin(a0), cz + .11 * math.cos(a0)]),
                     np.array([cx + .245, y + .11 * math.sin(a1), cz + .11 * math.cos(a1)])]
                m.tri("glass", P, X, [(0, 0), (1, 0), (1, 1)], col, .9)
            box(m, "metal", (cx + .3, y + .1, cz), (.12, .02, .26), lin(30, 30, 30), .6)          # visor
    head((0, 2.9 if not arm else 2.9, 0))
    if arm:
        tube(m, "metal", (0, H - .3, 0), (0, H - .3, -4.5), .05, .04, lin(70, 72, 70), .6)
        tube(m, "metal", (0, H - 1.2, 0), (0, H - .35, -1.6), .025, .025, lin(70, 72, 70), .6)
        head((0, H - .4, -3.6))
        box(m, "metal", (.02, H - 1.1, -1.9), (.04, .55, 1.7), lin(24, 92, 60), .7)                 # blank name board
    return m


def sign(kind):
    """road sign on a 2.6 m post, face towards +x. kinds: speed40, noparking, caution"""
    m = K.Mesh()
    tube(m, "metal", (0, 0, 0), (0, 2.75, 0), .03, .03, STEEL, .7)
    c = np.array([.04, 2.35, 0])
    def poly(pts, x, col):
        P = [np.array([x, c[1] + y, c[2] + z]) for z, y in pts]
        for i in range(1, len(P) - 1):
            m.tri("marking", [P[0], P[i], P[i + 1]], X, [(0, 0), (1, 0), (1, 1)], col, .8)
    def circle(r, x, col, segs=20):
        poly([(r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs)) for k in range(segs)], x, col)
    if kind == "caution":
        tri = [(-.4, -.3), (.4, -.3), (0, .4)]
        poly(tri, .04, RED)
        poly([(-.3, -.24), (.3, -.24), (0, .27)], .045, WHT)
        poly([(-.03, -.05), (.03, -.05), (.035, .17), (-.035, .17)], .05, BLK)
        poly([(-.03, -.17), (.03, -.17), (.03, -.11), (-.03, -.11)], .05, BLK)
    else:
        circle(.32, .04, RED)
        circle(.26, .045, WHT if kind == "speed40" else BLU)
        if kind == "speed40":
            def seg(z0, y0, z1, y1):
                poly([(z0, y0), (z1, y0), (z1, y1), (z0, y1)], .05, BLK)
            seg(-.17, -.02, -.13, .14); seg(-.17, -.02, -.04, .02); seg(-.08, -.14, -.04, .14)            # 4
            seg(.02, -.14, .06, .14); seg(.14, -.14, .18, .14); seg(.02, -.14, .18, -.1); seg(.02, .1, .18, .14)  # 0
        else:
            a = math.radians(45)
            poly([(-.26 * math.cos(a) - .03, -.26 * math.sin(a) + .03), (-.26 * math.cos(a) + .03, -.26 * math.sin(a) - .03),
                  (.26 * math.cos(a) + .03, .26 * math.sin(a) - .03), (.26 * math.cos(a) - .03, .26 * math.sin(a) + .03)], .05, RED)
    plate(m, "metal", -.3, .3, 2.0, 2.7, .035, STEEL, .6, n=-X)           # back
    return m


def shelter(ad):
    """bus shelter 4.2 m wide (z), 1.6 m deep, open towards +x (the road)"""
    m = K.Mesh()
    for z in (-2, 2):
        for x in (-.7, .6):
            tube(m, "metal", (x, 0, z), (x, 2.5 + (.05 if x < 0 else -.05), z), .04, .04, lin(70, 90, 110), .6, 6)
    for k in range(9):                                            # corrugated sloping roof
        z0, z1 = -2.15 + k * 4.3 / 9, -2.15 + (k + 1) * 4.3 / 9
        zm = (z0 + z1) / 2
        for za, zb, dy in ((z0, zm, .04), (zm, z1, -.04)):
            P = [np.array([-.85, 2.6, za]), np.array([.85, 2.48, za]), np.array([.85, 2.48 + dy, zb]), np.array([-.85, 2.6 + dy, zb])]
            m.quad("metal", P, UP, [(p[2], p[0]) for p in P], lin(150, 150, 146), .45)
    box(m, "metal", (-.3, .45, 0), (.4, .05, 3.4), lin(60, 80, 100), .6)              # bench
    for z in (-1.5, 1.5):
        box(m, "metal", (-.3, 0, z), (.05, .45, .05), lin(60, 80, 100), .6)
    box(m, "metal", (-.75, .2, 0), (.06, 2.0, 4.0), lin(150, 158, 160), .5)            # back panel
    m.quad("signs", [np.array([-.715, .8, -1.6]), np.array([-.715, .8, 1.6]), np.array([-.715, 1.6, 1.6]), np.array([-.715, 1.6, -1.6])],
           X, sign_uv(ad), (1, 1, 1), 1.0)
    return m


def billboard(ad):
    """unipole billboard: 9 m pole, 6 x 3 m board, art on both sides (faces +x and -x)"""
    m = K.Mesh()
    tube(m, "metal", (0, 0, 0), (0, 9.2, 0), .32, .24, lin(96, 98, 96), .5, 12)
    box(m, "metal", (0, 9.0, 0), (.5, .5, 6.4), lin(70, 72, 72), .5)
    box(m, "metal", (0, 9.4, 0), (.35, 3.2, 6.3), lin(64, 66, 66), .5)
    for s, i in ((1, ad), (-1, ad + 1)):
        P = [np.array([s * .18, 9.5, -3.0 * s]), np.array([s * .18, 9.5, 3.0 * s]), np.array([s * .18, 12.5, 3.0 * s]), np.array([s * .18, 12.5, -3.0 * s])]
        m.quad("signs", P, X * s, sign_uv(i), (1, 1, 1), 1.0)
    box(m, "metal", (.75, 9.35, 0), (1.0, .05, 6.2), lin(80, 80, 80), .5)               # catwalk
    for z in (-2, 0, 2):
        tube(m, "metal", (.9, 9.4, z), (1.3, 9.9, z), .02, .02, lin(40, 40, 40), .6, 4)
    return m


def pole(rng):
    """electric / phone pole for shop streets: 8.6 m, cross-arm with insulators, a meter box, cable coil"""
    m = K.Mesh()
    wood = rng.random() < .4
    col = lin(92, 70, 50) if wood else lin(118, 118, 114)
    tube(m, "wood" if wood else "metal", (0, 0, 0), (0, 8.6, 0), .13, .09, col, .5, 8)
    tube(m, "concrete", (0, 0, 0), (0, .5, 0), .2, .18, CONC, .4, 8)
    box(m, "metal", (0, 7.9, 0), (.1, .1, 1.6), lin(70, 70, 70), .5)
    for z in (-.7, -.25, .25, .7):
        tube(m, "glass", (0, 8.0, z), (0, 8.15, z), .035, .03, lin(200, 205, 200), .9, 6)
    box(m, "metal", (.16, 3.0, 0), (.16, .45, .3), lin(150, 152, 146), .45)
    tube(m, "wire", (.1, 5.6, -.2), (.1, 5.6, .2), .18, .18, lin(20, 20, 20), .6, 10, False)
    return m


# ------------------------------------------------------------------ plots: boundary walls, gates, huts, rubble
def wall(grille):
    """1 m of boundary wall along z (scaled to the run), 2.2 m high (scaled), 0.23 m thick; face +x = outside.
    Plaster in the 'skin' slot (painted per plot), damp base band, concrete coping; grille: iron rails on top"""
    m = K.Mesh()
    f = K.Frame(m, (0.115, .5), (0.115, -.5), (1, 0), 0.0)         # u along -z .. +z, w = +x
    f.box("skin", 0, 1, 0, 2.05, -.23, 0, (1, 1, 1), .8, back=True, top=False, bottom=False)
    f.box("plasterold", 0, 1, 0, .35, 0, .012, lin(150, 140, 124), .45, back=False, top=True, bottom=False)
    f.box("plasterold", 0, 1, 0, .35, -.242, -.23, lin(150, 140, 124), .45, back=False, top=True, bottom=False)
    f.box("concrete", 0, 1, 2.05, 2.2, -.27, .04, lin(168, 162, 150), .6, back=True)
    if grille:
        for z in (-.5, 0.0):
            tube(m, "metal", (0, 2.2, z), (0, 2.85, z), .012, .012, lin(40, 40, 40), .6, 4, False)
        for y in (2.5, 2.83):
            tube(m, "metal", (0, y, -.5), (0, y, .5), .012, .012, lin(40, 40, 40), .6, 4, False)
    return m


def pier():
    m = K.Mesh()
    box(m, "skin", (0, 0, 0), (.4, 2.35, .4), (1, 1, 1), .8)
    box(m, "concrete", (0, 2.35, 0), (.48, .12, .48), lin(168, 162, 150), .6)
    box(m, "plasterold", (0, 0, 0), (.42, .35, .42), lin(150, 140, 124), .45, top=True)
    return m


def gate(width, col):
    """steel gate filling `width` along z, 2.1 m high, sheet below and bars above"""
    m = K.Mesh()
    leaves = 2 if width > 1.6 else 1
    lw = width / leaves
    for k in range(leaves):
        z0 = -width / 2 + k * lw + .02
        z1 = z0 + lw - .04
        box(m, "metal", (0, 0.05, (z0 + z1) / 2), (.05, 1.25, z1 - z0), col, .55)                      # sheet
        for zz in np.arange(z0 + .06, z1 - .02, .14):
            tube(m, "metal", (0, 1.3, zz), (0, 2.1, zz), .012, .012, col, .55, 4, False)
        for y in (1.3, 1.7, 2.1):
            tube(m, "metal", (0, y, z0), (0, y, z1), .02, .02, col, .55, 4, False)
        for zz in (z0, z1):
            tube(m, "metal", (0, .05, zz), (0, 2.1, zz), .025, .025, col, .55, 4, False)
    return m


def hut():
    """guard room 2.2 x 2.0 x 2.6 m with a window towards +x and a door on -z"""
    m = K.Mesh()
    f = K.Frame(m, (1.1, 1.0), (1.1, -1.0), (1, 0), 0.0)
    f.box("skin", 0, 2.0, 0, 2.6, -2.2, 0, (1, 1, 1), .75, back=True, top=False, bottom=False)
    f.box("concrete", -.25, 2.25, 2.6, 2.75, -2.45, .25, lin(160, 156, 146), .55, back=True)
    f.rect("glass", .5, 1.5, 1.0, 1.9, .01, lin(60, 70, 76), .9)
    box(m, "wood", (-.2, 0, -1.01), (.9, 2.0, .03), lin(80, 60, 44), .5)
    return m


def rubble(rng, kind):
    """heap of broken blocks / bricks / bags on the ground, about 1.5 m across"""
    m = K.Mesh()
    cols = {"rubble": [lin(150, 142, 130), lin(120, 112, 100), lin(176, 168, 152)], "bricks": [lin(150, 82, 60), lin(128, 70, 52), lin(164, 96, 70)],
            "bags": [lin(206, 200, 186), lin(196, 186, 160)]}[kind]
    for i in range(14 if kind != "bags" else 6):
        x, z = rng.uniform(-.7, .7), rng.uniform(-.7, .7)
        r = 1 - (x * x + z * z) ** .5 / 1.0
        if kind == "bags":
            s = (.75, .16, .45)
            y = (i // 3) * .16
        else:
            s = (rng.uniform(.12, .4), rng.uniform(.06, .2), rng.uniform(.1, .35)) if kind == "rubble" else (.23, .075, .11)
            y = max(0, r * .35 * rng.random())
        box(m, "concrete" if kind != "bags" else "fabric", (x, y, z), s, rng.choice(cols), .5)
    return m


def litter(rng):
    """flat scraps (paper, plastic, wrappers) scattered over 2 x 2 m"""
    m = K.Mesh()
    cols = [lin(220, 220, 210), lin(40, 90, 160), lin(190, 40, 40), lin(60, 140, 60), lin(30, 30, 30), lin(230, 200, 60)]
    for i in range(18):
        x, z, s, a = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(.04, .14), rng.uniform(0, math.pi)
        d1, d2 = np.array([math.cos(a), 0, math.sin(a)]) * s, np.array([-math.sin(a), 0, math.cos(a)]) * s * .7
        c = np.array([x, .006 + i * .0004, z])
        m.quad("plastic" if i % 3 else "fabric", [c - d1 - d2, c + d1 - d2, c + d1 + d2, c - d1 + d2], UP, [(0, 0), (1, 0), (1, 1), (0, 1)], rng.choice(cols), .6)
    return m


# ------------------------------------------------------------------ roofs
def tank_stand(rng):
    """black / blue / white plastic tank on a 1.2 m steel or brick stand"""
    m = K.Mesh()
    c = rng.choice((lin(36, 36, 38), lin(46, 84, 140), lin(206, 204, 196)))
    if rng.random() < .5:
        for x in (-.45, .45):
            for z in (-.45, .45):
                tube(m, "metal", (x, 0, z), (x, 1.2, z), .03, .03, lin(80, 80, 78), .5, 4, False)
        box(m, "metal", (0, 1.2, 0), (1.1, .05, 1.1), lin(80, 80, 78), .5)
    else:
        box(m, "plasterold", (0, 0, 0), (1.1, 1.2, 1.1), lin(170, 158, 140), .5)
    r, h = rng.uniform(.5, .62), rng.uniform(1.0, 1.3)
    tube(m, "metal", (0, 1.25, 0), (0, 1.25 + h * .85, 0), r, r, c, .7, 14, False)
    tube(m, "metal", (0, 1.25 + h * .85, 0), (0, 1.25 + h, 0), r, r * .42, c, .7, 14, True)
    tube(m, "metal", (0, 1.25 + h, 0), (0, 1.33 + h, 0), r * .42, r * .42, c, .7, 10, True)
    return m


def roof_room(rng):
    """part storey on a roof: 4 x 3.5 x 2.8 m room, window + door towards +x, slab with drip edge"""
    m = K.Mesh()
    f = K.Frame(m, (2.0, 1.75), (2.0, -1.75), (1, 0), 0.0)
    f.box("skin", 0, 3.5, 0, 2.8, -4.0, 0, (1, 1, 1), .7, back=True, top=False, bottom=False)
    f.box("concrete", -.15, 3.65, 2.8, 2.95, -4.15, .15, lin(150, 146, 136), .5, back=True)
    f.rect("glass", .4, 1.6, 1.0, 2.1, .01, lin(60, 70, 76), .9)
    for zz in np.arange(.45, 1.6, .14):
        f.box("metal", zz, zz + .02, 1.0, 2.1, .01, .05, lin(40, 40, 40), .6, top=False, bottom=False)
    f.rect("wood", 2.2, 3.1, 0, 2.1, .01, rng.choice((lin(80, 60, 44), lin(60, 80, 90), lin(110, 50, 40))), .5)
    return m


def tin_shed(rng):
    """lean-to tin shed 3 x 2.5 m on poles (roof clutter / yard)"""
    m = K.Mesh()
    for x, z in ((-1.2, -1.4), (-1.2, 1.4), (1.2, -1.4), (1.2, 1.4)):
        tube(m, "metal", (x, 0, z), (x, 2.2 if x > 0 else 2.6, z), .03, .03, lin(70, 66, 60), .5, 4, False)
    for k in range(10):
        z0, z1 = -1.5 + k * .3, -1.5 + (k + 1) * .3
        zm = (z0 + z1) / 2
        for za, zb, dy in ((z0, zm, .03), (zm, z1, -.03)):
            P = [np.array([-1.3, 2.65, za]), np.array([1.3, 2.25, za]), np.array([1.3, 2.25 + dy, zb]), np.array([-1.3, 2.65 + dy, zb])]
            m.quad("metal", P, UP, [(p[2], p[0]) for p in P], rng.choice((lin(130, 110, 90), lin(150, 150, 146), lin(120, 70, 50))), .4)
    return m


def solar(rng):
    m = K.Mesh()
    for x in (-.6, .6):
        tube(m, "metal", (x, 0, -.9), (x, .3, -.9), .02, .02, lin(150, 150, 150), .6, 4, False)
        tube(m, "metal", (x, 0, .9), (x, 1.1, .9), .02, .02, lin(150, 150, 150), .6, 4, False)
    P = [np.array([-.8, .32, -1.0]), np.array([.8, .32, -1.0]), np.array([.8, 1.12, 1.0]), np.array([-.8, 1.12, 1.0])]
    m.quad("glass", P, UP, [(0, 0), (1, 0), (1, 1), (0, 1)], lin(24, 34, 60), .9)
    for k in range(1, 4):
        a, b = P[0] + (P[3] - P[0]) * k / 4, P[1] + (P[2] - P[1]) * k / 4
        m.quad("metal", [a + UP * .005, b + UP * .005, b + UP * .005 + (P[3] - P[0]) * .01, a + UP * .005 + (P[3] - P[0]) * .01], UP, [(0, 0), (1, 0), (1, 1), (0, 1)], lin(170, 170, 170), .8)
    return m


def laundry(rng):
    """line between two poles (4 m along z) with clothes"""
    m = K.Mesh()
    for z in (-2, 2):
        tube(m, "metal", (0, 0, z), (0, 1.9, z), .02, .02, lin(90, 90, 90), .6, 4, False)
    tube(m, "wire", (0, 1.85, -2), (0, 1.85, 2), .006, .006, lin(200, 200, 200), .6, 3, False)
    cols = [lin(200, 40, 50), lin(40, 80, 160), lin(230, 230, 220), lin(60, 130, 80), lin(220, 180, 60), lin(120, 60, 130)]
    z = -1.8
    while z < 1.6:
        w, h = rng.uniform(.35, .7), rng.uniform(.4, .9)
        P = [np.array([0, 1.85 - h, z]), np.array([0, 1.85 - h, z + w]), np.array([0, 1.85, z + w]), np.array([0, 1.85, z])]
        m.quad("fabric", P, X, [(0, 0), (1, 0), (1, 1), (0, 1)], rng.choice(cols), .7)
        z += w + rng.uniform(.05, .3)
    return m


def mast():
    """phone mast on a tall roof: 14 m lattice-looking pole with panel antennas"""
    m = K.Mesh()
    tube(m, "metal", (0, 0, 0), (0, 14, 0), .2, .12, lin(160, 160, 156), .6, 6)
    for k in range(3):
        a = 2 * math.pi * k / 3
        d = np.array([math.cos(a), 0, math.sin(a)])
        box(m, "metal", tuple(d * .45 + UP * 12.2), (.18, 1.3, .3), lin(210, 210, 206), .7)
        tube(m, "metal", d * .12 + UP * 0, d * .9 + UP * 0, .05, .05, lin(150, 150, 146), .5, 4, False)
    box(m, "metal", (0, 0, 1.4), (1.0, 1.6, .8), lin(190, 190, 186), .5)
    return m


def write(name, m, info):
    w = E.GLBWriter()
    w.mesh(name, m.prims())
    w.write(OUT / f"{name}.glb")
    info[name] = m.ntris()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("DK_*.glb"):
        f.unlink()
    info = {}
    write("DK_Manhole", manhole(), info)
    write("DK_Grate", grate(), info)
    for wdt in (5, 6.5, 8, 10):
        write(f"DK_Breaker{int(wdt * 10)}", breaker(wdt), info)
    write("DK_Jersey", jersey(False), info)
    write("DK_JerseyP", jersey(True), info)
    write("DK_Signal", signal(False), info)
    write("DK_SignalArm", signal(True), info)
    for k in ("speed40", "noparking", "caution"):
        write(f"DK_Sign_{k}", sign(k), info)
    for i in range(3):
        write(f"DK_Shelter{i}", shelter(7 + i * 11), info)
    for i in range(4):
        write(f"DK_Billboard{i}", billboard(3 + i * 13), info)
    for i in range(2):
        write(f"DK_Pole{i}", pole(random.Random(i)), info)
    write("DK_Wall", wall(False), info)
    write("DK_WallGrille", wall(True), info)
    write("DK_Pier", pier(), info)
    for i, col in enumerate((lin(30, 30, 30), lin(40, 70, 50), lin(90, 30, 30), lin(120, 124, 128))):
        write(f"DK_GateCar{i}", gate(3.0, col), info)
        write(f"DK_GatePed{i}", gate(1.0, col), info)
    write("DK_Hut", hut(), info)
    for i, k in enumerate(("rubble", "rubble", "bricks", "bags")):
        write(f"DK_Rubble{i}", rubble(random.Random(40 + i), k), info)
    for i in range(2):
        write(f"DK_Litter{i}", litter(random.Random(60 + i)), info)
    for i in range(4):
        write(f"DK_TankStand{i}", tank_stand(random.Random(80 + i)), info)
    for i in range(2):
        write(f"DK_RoofRoom{i}", roof_room(random.Random(90 + i)), info)
        write(f"DK_Shed{i}", tin_shed(random.Random(95 + i)), info)
        write(f"DK_Laundry{i}", laundry(random.Random(97 + i)), info)
    write("DK_Solar", solar(random.Random(99)), info)
    write("DK_Mast", mast(), info)
    (OUT.parent / "kit.json").write_text(json.dumps(info, indent=1))
    print(len(info), "pieces", info)


if __name__ == "__main__":
    main()
