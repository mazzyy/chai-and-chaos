"""Karachi traffic signals, four styles:
  pole     - 4.2 m pole, a 3-aspect head with yellow/black backboard and visors, a red countdown timer box under it
  mast     - 7 m pole with a long arm over the road carrying two heads and a blue street-name board (blank)
  ped      - short pedestrian signal: red / green figure boxes and a push-button box
  blinker  - solar amber blinker: one amber lamp, a tilted solar panel and battery box on top of the pole
Lamps that are 'on' use the glow material; the others are dark lenses. Mesh space as kit.py (x east, y up, z south)."""
import math

import numpy as np

import kit as K
from kit import lin, tube

UP = np.array([0, 1.0, 0])
POLE, BLACK = lin(70, 74, 76), lin(18, 18, 20)
ON = {"red": lin(255, 40, 30), "amber": lin(255, 170, 20), "green": lin(40, 255, 120)}
OFF = {"red": lin(70, 14, 12), "amber": lin(80, 54, 10), "green": lin(12, 60, 30)}


def lens(f, u, v, w, r, colour, on):
    """round lamp (12-sided) with a visor hood above it"""
    k = 12
    c = f.P(u, v, w + .01)
    pts = [f.P(u + r * math.cos(2 * math.pi * i / k), v + r * math.sin(2 * math.pi * i / k), w + .01) for i in range(k)]
    for i in range(k):
        f.m.tri("glow" if on else "glass", [c, pts[i], pts[(i + 1) % k]], f.n, [(0, 0), (1, 0), (1, 1)], (ON if on else OFF)[colour], 1, 0)
    for i in range(6):                                                    # visor: half tube over the top of the lens
        t0, t1 = math.pi * i / 6, math.pi * (i + 1) / 6
        a0 = (u + (r + .03) * math.cos(t0), v + (r + .03) * math.sin(t0))
        a1 = (u + (r + .03) * math.cos(t1), v + (r + .03) * math.sin(t1))
        p = [f.P(a0[0], a0[1], w), f.P(a1[0], a1[1], w), f.P(a1[0], a1[1], w + .22), f.P(a0[0], a0[1], w + .22)]
        nn = np.cross(p[1] - p[0], p[3] - p[0]); nn /= np.linalg.norm(nn) + 1e-9
        f.m.quad("metal", p, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], BLACK, .7, 0)
        f.m.quad("metal", p[::-1], -nn, [(0, 0), (1, 0), (1, 1), (0, 1)], BLACK, .7, 0)


def head(m, centre, d, y_bottom, state="red", aspects=("red", "amber", "green"), board=True):
    """signal head facing d (towards the drivers it controls)"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    t = np.array([-d[1], d[0]])
    c = np.asarray(centre, float)
    f = K.Frame(m, c - t * .17, c + t * .17, d, 0)
    h = .36 * len(aspects) + .1
    f.box("metal", 0, .34, y_bottom, y_bottom + h, -.15, .1, BLACK, .7, back=True)                # housing
    if board:                                                                                    # backboard, yellow border
        f.box("metal", -.14, .48, y_bottom - .12, y_bottom + h + .12, -.18, -.16, BLACK, .7, back=True)
        for (u0, u1, v0, v1) in ((-.14, .48, y_bottom + h + .06, y_bottom + h + .12), (-.14, .48, y_bottom - .12, y_bottom - .06),
                                 (-.14, -.08, y_bottom - .12, y_bottom + h + .12), (.42, .48, y_bottom - .12, y_bottom + h + .12)):
            f.box("paint", u0, u1, v0, v1, -.16, -.155, lin(240, 200, 30), .6)
    for i, col in enumerate(aspects[::-1]):
        lens(f, .17, y_bottom + .23 + i * .36, .1, .12, col, col == state)
    return f


def pole(m, base, d, state="red", timer=True, second=None):
    """standard Karachi signal pole at a corner; optional second head facing another road"""
    B = np.array([base[0], 0.0, base[1]])
    tube(m, "concrete", B - UP * .1, B + UP * .25, .3, .28, lin(170, 166, 158), .5, 0, 10)
    tube(m, "metal", B + UP * .25, B + UP * 4.3, .09, .08, POLE, .5, 0, 10)
    for k in range(int(4 / .5)):                                                                 # black / white bands at the foot
        if k < 3:
            tube(m, "paint", B + UP * (.3 + k * .4), B + UP * (.5 + k * .4), .095, .095, lin(20, 20, 20) if k % 2 == 0 else lin(240, 240, 236), .5, 0, 10)
    d = np.asarray(d, float) / np.linalg.norm(d)
    off = np.asarray(base, float) + d * .22
    head(m, off, d, 2.9, state)
    if timer:                                                                                    # countdown timer box
        t = np.array([-d[1], d[0]])
        f = K.Frame(m, off - t * .22, off + t * .22, d, 0)
        f.box("metal", 0, .44, 2.25, 2.75, -.12, .1, BLACK, .7, back=True)
        f.box("glow", .07, .37, 2.35, 2.65, .1, .11, ON["red"] if state == "red" else ON["green"], 1)
    if second is not None:
        s2 = np.asarray(second, float) / np.linalg.norm(second)
        head(m, np.asarray(base, float) + s2 * .22, s2, 2.9, "green" if state == "red" else "red")
    tube(m, "metal", B + UP * 4.3, B + UP * 4.4, .11, .02, POLE, .5, 0, 10, True)


def mast(m, base, d_road, reach, state="green", sign=True):
    """tall pole at the roadside with an arm reaching `reach` m over the road; two heads face oncoming traffic d_road"""
    d_road = np.asarray(d_road, float) / np.linalg.norm(d_road)          # direction drivers face (the heads look back at them)
    across = np.array([-d_road[1], d_road[0]])
    B = np.array([base[0], 0.0, base[1]])
    tube(m, "concrete", B - UP * .1, B + UP * .35, .45, .42, lin(170, 166, 158), .5, 0, 12)
    tube(m, "metal", B + UP * .35, B + UP * 7.2, .17, .13, POLE, .5, 0, 12)
    tip = B + np.array([across[0], 0, across[1]]) * reach + UP * 6.9
    tube(m, "metal", B + UP * 6.9, tip, .1, .06, POLE, .5, 0, 8)
    tube(m, "metal", B + UP * 5.6, B + np.array([across[0], 0, across[1]]) * reach * .4 + UP * 6.85, .05, .05, POLE, .5, 0, 6)   # strut
    for fr in (.55, .92):
        c = np.asarray(base, float) + across * reach * fr
        tube(m, "metal", np.array([c[0], 6.9, c[1]]), np.array([c[0], 6.45, c[1]]), .03, .03, POLE, .5, 0, 4)
        head(m, c, -d_road, 5.2, state)
    if sign:                                                                                     # blue street-name board (blank)
        c = np.asarray(base, float) + across * reach * .25
        f = K.Frame(m, c - across * 1.2, c + across * 1.2, -d_road, 0)
        f.box("metal", 0, 2.4, 6.95, 7.6, -.03, .03, lin(20, 60, 150), .7, back=True)
        f.box("metal", .06, 2.34, 7.0, 7.03, .03, .035, lin(240, 240, 240), .7)
        f.box("metal", .06, 2.34, 7.52, 7.55, .03, .035, lin(240, 240, 240), .7)
    head(m, np.asarray(base, float) + (-d_road) * .25, -d_road, 2.9, state, board=False)        # repeater on the pole


def ped(m, base, d, walk=False):
    B = np.array([base[0], 0.0, base[1]])
    tube(m, "metal", B, B + UP * 3.1, .07, .06, POLE, .5, 0, 8)
    d = np.asarray(d, float) / np.linalg.norm(d)
    t = np.array([-d[1], d[0]])
    c = np.asarray(base, float) + d * .18
    f = K.Frame(m, c - t * .17, c + t * .17, d, 0)
    f.box("metal", 0, .34, 2.1, 2.85, -.12, .1, BLACK, .7, back=True)
    for v, col, on in ((2.5, "red", not walk), (2.15, "green", walk)):
        f.box("glow" if on else "glass", .07, .27, v, v + .3, .1, .11, (ON if on else OFF)[col], 1)
    f.box("metal", .02, .32, 1.05, 1.4, -.1, .08, lin(240, 200, 30), .6, back=True)               # push button box
    f.box("metal", .12, .22, 1.18, 1.28, .08, .11, BLACK, .7)


def blinker(m, base, d):
    B = np.array([base[0], 0.0, base[1]])
    tube(m, "metal", B, B + UP * 4.6, .08, .07, POLE, .5, 0, 8)
    d = np.asarray(d, float) / np.linalg.norm(d)
    head(m, np.asarray(base, float) + d * .2, d, 3.2, "amber", aspects=("amber",))
    t = np.array([-d[1], d[0]])
    f = K.Frame(m, np.asarray(base) - t * .5, np.asarray(base) + t * .5, d, 0)
    f.box("metal", .2, .8, 2.0, 2.5, -.15, .15, lin(200, 200, 196), .6, back=True)                # battery box
    p = [f.P(0, 4.7, -.4), f.P(1.0, 4.7, -.4), f.P(1.0, 5.15, .35), f.P(0, 5.15, .35)]             # tilted solar panel
    nn = np.cross(p[1] - p[0], p[3] - p[0]); nn /= np.linalg.norm(nn)
    if nn[1] < 0:
        nn = -nn
    m.quad("solar", p, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], lin(20, 28, 48), 1, 0)
    m.quad("metal", [q - UP * .03 for q in p][::-1], -nn, [(0, 0)] * 4, lin(170, 170, 166), .6, 0)
    tube(m, "metal", B + UP * 4.6, B + UP * 4.9, .05, .05, POLE, .5, 0, 6)


def junction(m, J, legs, rng):
    """signals round a junction. legs: list of (unit direction away from J along the road, road half width).
    Big junctions get mast arms, the rest corner poles; one pedestrian signal per leg."""
    J = np.asarray(J, float)
    big = len(legs) >= 3 and max(h for _, h in legs) >= 4.5
    for i, (v, h) in enumerate(legs):
        v = np.asarray(v, float) / np.linalg.norm(v)
        n = np.array([-v[1], v[0]])
        corner = J + v * (h + 7.5) + n * (h + 1.6)                         # kerb corner on the right of incoming traffic
        state = "red" if i % 2 == 0 else "green"
        if big and i % 2 == 0:
            mast(m, corner, -v, reach=h + .5, state=state)
        else:
            pole(m, corner, v, state=state, timer=rng.random() < .8)
        ped(m, J + v * (h + 4.0) - n * (h + 1.4), n, walk=(state == "red"))


def find_junctions(roads, area, kinds=("primary", "secondary", "tertiary"), merge=22.0):
    """roads: [(LineString, half width, highway kind)]. Returns [(J (x, z), [(direction away from J, half width), ...])]
    for every crossing of two roads of the given kinds inside area (crossings closer than merge are one junction)."""
    from shapely.geometry import Point
    main = [(L, h) for L, h, k in roads if k in kinds and L.length > 20]
    pts = []
    for i in range(len(main)):
        for j in range(i + 1, len(main)):
            x = main[i][0].intersection(main[j][0])
            for g in (getattr(x, "geoms", None) or [x]):
                if g.geom_type == "Point" and area.contains(g):
                    pts.append(np.array([g.x, g.y]))
    groups = []
    for p in pts:
        for gp in groups:
            if np.linalg.norm(gp[0] - p) < merge:
                gp.append(p); break
        else:
            groups.append([p])
    out = []
    for gp in groups:
        J = np.mean(gp, 0)
        legs = []
        for L, h in main:
            if L.distance(Point(*J)) > merge:
                continue
            s0 = L.project(Point(*J))
            for sgn in (1, -1):
                s1 = s0 + sgn * 15
                if 0 <= s1 <= L.length:
                    q = L.interpolate(s1)
                    v = np.array([q.x, q.y]) - J
                    if np.linalg.norm(v) > 3 and all(np.dot(v / np.linalg.norm(v), u) < .85 for u, _ in legs):
                        legs.append((v / np.linalg.norm(v), h))
        if len(legs) >= 3:
            out.append((J, legs[:4]))
    return out
