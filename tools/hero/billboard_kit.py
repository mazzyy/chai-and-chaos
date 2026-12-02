"""Karachi billboards, detailed: unipole (flat or V), rooftop frame, gantry over a road, building wrap, LED screen, and
vertical lamp-post banners. Posters use the 'poster' material = one cell of the poster atlas
(assets/staging/hero/tex/poster_c.jpg: 2 columns x 3 rows, each cell 3:1); fictional brands only.
Mesh space as kit.py: metres, x = east, y = up, z = south."""
import math

import numpy as np

import kit as K
from kit import lin, tube

UP = np.array([0, 1.0, 0])
N_ADS, PARTY_3P, PARTY_QM = 12, 12, 13              # poster sheet cells (tools/hero/posters.py): 0..11 ads, 12 and 13 used once each
PART = {12: (.167, .833)}                            # the 3P poster is 2:1: only the middle of its cell
STEEL, DARK, RUST = lin(146, 150, 150), lin(38, 40, 42), lin(120, 84, 60)


def cell_uv(k, u0=0.0, u1=1.0):
    """uv of poster k (optionally only the part u0..u1 across it, for narrow banners)"""
    c, r = k % 2, (k // 2) % 12
    a, b = c / 2 + .002, (c + 1) / 2 - .002
    a, b = a + (b - a) * u0, a + (b - a) * u1
    v0, v1 = r / 12 + .001, (r + 1) / 12 - .001
    return [(a, v1), (b, v1), (b, v0), (a, v0)]                     # bottom-left, bottom-right, top-right, top-left


def poster(f, u0, u1, v0, v1, w, k, mat="poster", part=None):
    part = part or PART.get(k, (0.0, 1.0))
    p = [f.P(u0, v0, w), f.P(u1, v0, w), f.P(u1, v1, w), f.P(u0, v1, w)]
    uv = cell_uv(k, *part)
    right = np.array([f.n[2], -f.n[0]])                    # what a viewer facing this side sees as "right" (x east, z south)
    if f.d[[0, 2]] @ right < 0:                            # frame runs right-to-left for the viewer: mirror the picture back
        uv = [uv[1], uv[0], uv[3], uv[2]]
    f.m.quad(mat, p, f.n, uv, (1, 1, 1), 1, f.seed)


def truss(f, L, y0, y1, w, a=.55):
    """steel back frame of a panel: top / bottom chords, verticals every 1.5 m, diagonals"""
    for y in (y0 + .15, (y0 + y1) / 2, y1 - .15):
        f.rod("metal", (0, y, w), (L, y, w), .05, STEEL, a)
    us = np.arange(0, L + .01, 1.5)
    for u in us:
        f.rod("metal", (u, y0, w), (u, y1, w), .045, STEEL, a)
    for u_a, u_b in zip(us[:-1], us[1:]):
        f.rod("metal", (u_a, y0 + .15, w), (u_b, (y0 + y1) / 2, w), .03, STEEL, a)
        f.rod("metal", (u_a, (y0 + y1) / 2, w), (u_b, y1 - .15, w), .03, STEEL, a)


def face(m, a, b, n, y0, y1, k, back_truss=True, lamps=True, depth=.25):
    """one poster face on ground line a -> b facing n: framed poster, catwalk with railing, flood lights; truss behind"""
    f = K.Frame(m, a, b, n, 0)
    L = f.L
    f.box("metal", -.12, L + .12, y0 - .12, y1 + .12, 0, depth, DARK, .6)                        # backing plate + frame
    poster(f, .05, L - .05, y0 + .05, y1 - .05, depth + .01, k)
    for (u0, u1, v0, v1) in ((-.12, L + .12, y1, y1 + .12), (-.12, L + .12, y0 - .12, y0), (-.12, 0, y0, y1), (L, L + .12, y0, y1)):
        f.box("metal", u0, u1, v0, v1, depth, depth + .06, lin(200, 200, 196), .7)                 # light trim round the poster
    for x in np.arange(3.0, L - 1, 3.0):                                                         # vinyl joints
        f.box("metal", x - .01, x + .01, y0 + .05, y1 - .05, depth + .011, depth + .013, lin(110, 110, 110), .9)
    f.box("metal", -.3, L + .3, y0 - .4, y0 - .3, depth, depth + 1.0, STEEL, .5)                  # catwalk grating
    for x in np.arange(-.3, L + .31, .25):
        f.box("metal", x, x + .03, y0 - .3, y0 - .29, depth, depth + 1.0, DARK, .5)
    for u in np.arange(-.3, L + .31, 1.5):                                                        # railing
        f.rod("metal", (u, y0 - .3, depth + .95), (u, y0 + .75, depth + .95), .02, STEEL, .5)
    for y in (y0 + .2, y0 + .75):
        f.rod("metal", (-.3, y, depth + .95), (L + .3, y, depth + .95), .018, STEEL, .5)
    if lamps:
        for u in np.linspace(L * .12, L * .88, 4):                                               # flood lights on goose-neck arms
            f.rod("metal", (u, y1 + .12, depth), (u, y1 + .7, depth + .5), .035, DARK, .6)
            f.rod("metal", (u, y1 + .7, depth + .5), (u, y1 + .55, depth + 1.3), .035, DARK, .6)
            f.box("metal", u - .28, u + .28, y1 + .35, y1 + .62, depth + 1.15, depth + 1.55, DARK, .6)
            f.box("glow", u - .24, u + .24, y1 + .34, y1 + .35, depth + 1.18, depth + 1.52, lin(255, 245, 225), 1)
    if back_truss:
        truss(f, L, y0, y1, -.25)
    return f


def column(m, base, H, r=.45):
    """tapered steel column on a base plate with bolts, an access ladder with a safety cage up the side"""
    B = np.array([base[0], 0.0, base[1]])
    tube(m, "concrete", B - UP * .1, B + UP * .45, r * 2.4, r * 2.3, lin(170, 166, 158), .5, 0, 16)    # concrete footing
    tube(m, "metal", B + UP * .45, B + UP * .5, r * 1.7, r * 1.7, DARK, .6, 0, 16)                    # base plate
    for k in range(8):
        t = 2 * math.pi * k / 8
        p = B + UP * .5 + np.array([math.cos(t), 0, math.sin(t)]) * r * 1.45
        tube(m, "metal", p, p + UP * .08, .03, .03, DARK, .6, 0, 6)
    tube(m, "metal", B + UP * .5, B + UP * H, r, r * .75, STEEL, .5, 0, 14)
    lad = B + np.array([r + .25, 0, 0])
    for s in (-.2, .2):
        tube(m, "metal", lad + np.array([0, 2.5, s]), lad + np.array([0, H, s]), .02, .02, DARK, .6, 0, 4)
    for y in np.arange(2.7, H, .3):
        tube(m, "metal", lad + np.array([0, y, -.2]), lad + np.array([0, y, .2]), .015, .015, DARK, .6, 0, 4)
    for y in np.arange(4.0, H, 1.2):                                                             # safety cage hoops
        pts = [lad + np.array([.35 * math.cos(t), y, .35 * math.sin(t)]) for t in np.linspace(-math.pi / 2, math.pi / 2, 7)]
        for p, q in zip(pts[:-1], pts[1:]):
            tube(m, "metal", p + np.array([.0, 0, 0]), q, .012, .012, DARK, .6, 0, 3)


def unipole(m, base, d, H=10.5, W=12.0, Hp=4.0, k_front=0, k_back=1, vee=0.0):
    """column + double-sided head; vee > 0 opens the two faces into a V (degrees) so both directions of traffic see one"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    base = np.asarray(base, float)
    column(m, base, H)
    cap = np.array([base[0], H, base[1]])
    t = np.array([-d[1], d[0]])
    for sgn, k in ((1, k_front), (-1, k_back)):
        ang = math.radians(vee / 2) * sgn
        dd = d * sgn
        if vee:                                                                                  # rotate each face about the column
            c, s = math.cos(ang), math.sin(ang)
            dd = np.array([dd[0] * c - dd[1] * s, dd[0] * s + dd[1] * c])
        tt = np.array([-dd[1], dd[0]])
        mid = base + dd * (.35 if not vee else .6)
        face(m, mid - tt * W / 2, mid + tt * W / 2, dd, H, H + Hp, k, back_truss=False)
    f = K.Frame(m, base - t * W / 2, base + t * W / 2, d, 0)                                     # shared truss between the faces
    truss(f, W, H, H + Hp, 0)
    f.box("metal", W / 2 - 1.2, W / 2 + 1.2, H - .4, H, -.6, .6, STEEL, .5)                       # head bracket
    return f


def rooftop(m, centre, d, roof_y, W=10.0, Hp=3.5, k=2):
    d = np.asarray(d, float) / np.linalg.norm(d)
    t = np.array([-d[1], d[0]])
    c = np.asarray(centre, float)
    legs = []
    for s_ in np.linspace(-(W / 2 - .4), W / 2 - .4, 4):
        for back in (0.0, 1.8):
            p = c + t * s_ - d * back
            P0 = np.array([p[0], roof_y, p[1]])
            tube(m, "metal", P0, P0 + UP * (2.2 + Hp), .07, .07, STEEL, .5, 0, 6)
            legs.append(P0)
    for i in range(0, len(legs) - 2, 2):                                                         # X bracing
        a, b = legs[i], legs[i + 2]
        tube(m, "metal", a + UP * .3, b + UP * 2.0, .035, .035, STEEL, .5, 0, 4)
        tube(m, "metal", b + UP * .3, a + UP * 2.0, .035, .035, STEEL, .5, 0, 4)
    for i in range(0, len(legs), 2):
        tube(m, "metal", legs[i] + UP * 1.2, legs[i + 1] + UP * 2.4, .035, .035, STEEL, .5, 0, 4)
    return face(m, c - t * W / 2, c + t * W / 2, d, roof_y + 2.2, roof_y + 2.2 + Hp, k)


def gantry(m, p0, p1, H=6.0, Hp=2.6, k_front=4, k_back=5):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    for p in (p0, p1):
        P = np.array([p[0], 0.0, p[1]])
        tube(m, "concrete", P - UP * .1, P + UP * .4, .8, .75, lin(170, 166, 158), .5, 0, 12)
        tube(m, "metal", P + UP * .4, P + UP * (H + Hp + .3), .32, .28, STEEL, .5, 0, 12)
    e = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([e[1], -e[0]])
    f = face(m, p1 - e * .6 - n * .3, p0 + e * .6 - n * .3, -n, H, H + Hp, k_front, back_truss=False, lamps=False)   # faces point outward
    face(m, p0 + e * .6 + n * .3, p1 - e * .6 + n * .3, n, H, H + Hp, k_back, back_truss=False, lamps=False)
    return f


def wrap(m, wall_a, wall_b, n, y0, y1, k):
    """vinyl building wrap hung on a facade (ropes at the corners, slightly off the wall)"""
    f = K.Frame(m, wall_a, wall_b, n, 0)
    L = f.L
    poster(f, .2, L - .2, y0, y1, .35, k)
    f.box("metal", .1, L - .1, y1, y1 + .15, .2, .4, DARK, .6)                                   # top hanging bar
    f.box("metal", .1, L - .1, y0 - .15, y0, .2, .4, DARK, .6)
    for u in (.3, L - .3):
        f.rod("metal", (u, y1 + .15, .3), (u, y1 + 1.2, .05), .015, lin(60, 60, 60), .6)
    return f


def led(m, base, d, H=7.0, W=8.0, Hp=4.5, k=1):
    """LED screen on two posts: thick black bezel, bright picture, service box"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    t = np.array([-d[1], d[0]])
    for s_ in (-W / 2 + 1, W / 2 - 1):
        p = np.asarray(base) + t * s_
        P = np.array([p[0], 0.0, p[1]])
        tube(m, "metal", P, P + UP * (H + Hp * .5), .25, .25, DARK, .6, 0, 10)
    a, b = np.asarray(base) - t * W / 2, np.asarray(base) + t * W / 2
    f = K.Frame(m, a, b, d, 0)
    f.box("metal", -.35, W + .35, H - .35, H + Hp + .35, -.5, .25, lin(18, 18, 20), .8, back=True)
    poster(f, 0, W, H, H + Hp, .26, k, mat="led")
    f.box("metal", W / 2 - .6, W / 2 + .6, 2.0, 3.2, -.25, .25, lin(150, 150, 146), .5, back=True)  # control cabinet
    return f


def pole_banners(m, base, d, H=5.0, k=0):
    """pair of vertical banners on a street-light pole (each shows a slice of one poster)"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    t = np.array([-d[1], d[0]])
    for side, part in ((1, (.0, .34)), (-1, (.66, 1.0))):
        a = np.asarray(base) + t * side * .15
        b = a + t * side * .9
        if side < 0:
            a, b = b, a
        f = K.Frame(m, a, b, d, 0)
        f.box("metal", -.03, f.L + .03, H + 2.45, H + 2.5, -.03, .03, DARK, .6)
        f.box("metal", -.03, f.L + .03, H - .05, H, -.03, .03, DARK, .6)
        poster(f, 0, f.L, H, H + 2.45, .012, k, part=part)
        g = K.Frame(m, b, a, -d, 0)
        poster(g, 0, g.L, H, H + 2.45, .012, k, part=part)
