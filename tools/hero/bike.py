"""Generic 70cc commuter motorbike (the everyday Karachi bike; no real make or logo copied).
Frame: metres, x forward, y up, z right; ground at y = 0, wheels at x = +-0.62 (radius 0.30).
  SM_Bike_Body   frame, tank, seat, engine, exhaust, forks, handlebar, lamp, mudguards, carrier
  SM_Bike_Wheel  one wheel centred at its axle (spins about z)
Output: build/hero/bike/*.glb"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
from kit import lin  # noqa: E402

RED, BLACK, CHROME, GREY, RUB = lin(178, 22, 26), lin(22, 22, 24), lin(200, 204, 208), lin(92, 94, 98), lin(18, 18, 18)
V = lambda x, y, z=0.0: np.array([x, y, z])


def box(m, mat, c, sx, sy, sz, col, a=.9):
    """axis-aligned box centred at c"""
    x, y, z = c; hx, hy, hz = sx / 2, sy / 2, sz / 2
    P = lambda i, j, k: V(x + i * hx, y + j * hy, z + k * hz)
    for n, q in ((V(1, 0, 0), [P(1, -1, -1), P(1, 1, -1), P(1, 1, 1), P(1, -1, 1)]), (V(-1, 0, 0), [P(-1, -1, -1), P(-1, 1, -1), P(-1, 1, 1), P(-1, -1, 1)]),
                 (V(0, 1, 0), [P(-1, 1, -1), P(1, 1, -1), P(1, 1, 1), P(-1, 1, 1)]), (V(0, -1, 0), [P(-1, -1, -1), P(1, -1, -1), P(1, -1, 1), P(-1, -1, 1)]),
                 (V(0, 0, 1), [P(-1, -1, 1), P(1, -1, 1), P(1, 1, 1), P(-1, 1, 1)]), (V(0, 0, -1), [P(-1, -1, -1), P(1, -1, -1), P(1, 1, -1), P(-1, 1, -1)])):
        m.quad(mat, q, n, [(0, 0), (1, 0), (1, 1), (0, 1)], col, a)


def body():
    m = K.Mesh()
    t = lambda a, b, r, col=GREY, mat="metal", r2=None, cap=False: K.tube(m, mat, a, b, r, r2 or r, col, .85, 0, 10, cap)
    t(V(.48, .95), V(.62, .3, .1), .025, CHROME); t(V(.48, .95), V(.62, .3, -.1), .025, CHROME)      # forks
    t(V(.48, .95, -.36), V(.48, .95, .36), .016, CHROME)                                             # handlebar
    for s in (1, -1):
        t(V(.48, .95, s * .3), V(.48, .95, s * .38), .022, BLACK, "rubber")                          # grips
        t(V(.5, 1.0, s * .16), V(.47, 1.1, s * .26), .006, CHROME); box(m, "metal", (.47, 1.11, s * .27), .03, .02, .07, CHROME)   # mirrors
    t(V(.58, .88), V(.66, .88), .085, CHROME, cap=True); K.tube(m, "glow", V(.66, .88), V(.665, .88), .075, .075, lin(255, 245, 220), 1, 0, 10, True)   # headlamp
    t(V(.48, .95), V(-.1, .62), .03, RED)                                                             # backbone
    t(V(.1, .62), V(-.62, .32), .025, GREY); t(V(-.25, .62), V(-.62, .32, .08), .02, GREY)           # rear frame / swing arm
    for s in (1, -1):
        t(V(-.62, .32, s * .09), V(-.05, .35, s * .09), .02, BLACK)                                    # swing arm sides
        t(V(-.55, .32, s * .1), V(-.35, .62, s * .1), .025, CHROME)                                    # shocks
    # tank (red, rounded) + side panels + seat
    K.tube(m, "paint", V(.32, .82), V(-.02, .74), .13, .15, RED, .95, 0, 14, True)
    K.tube(m, "paint", V(.32, .82), V(.36, .83), .13, .1, RED, .95, 0, 14, True)
    box(m, "paint", (-.16, .63, 0), .26, .18, .24, RED, .95)
    box(m, "leather", (-.38, .76, 0), .56, .09, .26, BLACK, .9)
    box(m, "metal", (-.75, .74, 0), .28, .03, .2, GREY)                                               # carrier
    box(m, "plastic", (-.79, .64, 0), .06, .05, .12, lin(200, 30, 20), .9)                            # tail lamp
    # engine block + cylinder fins + exhaust
    box(m, "metal", (.08, .36, 0), .3, .24, .22, GREY, .7)
    for k in range(5):
        box(m, "metal", (.24, .46 + k * .035, 0), .14, .012, .2, GREY, .7)
    t(V(.24, .38, .1), V(.1, .24, .16), .025, CHROME); t(V(.1, .24, .16), V(-.6, .3, .16), .035, CHROME, r2=.045, cap=True)
    # mudguards
    for x0, x1, r in ((.62, .62, .34), (-.62, -.62, .34)):
        pts = [V(x0 + r * math.cos(a), .3 + r * math.sin(a)) for a in np.linspace(math.radians(30), math.radians(150), 9)]
        for p, q in zip(pts[:-1], pts[1:]):
            m.quad("paint", [p + V(0, 0, -.06), q + V(0, 0, -.06), q + V(0, 0, .06), p + V(0, 0, .06)], (p + q) / 2 - V(x0, .3), [(0, 0), (1, 0), (1, 1), (0, 1)], CHROME if x0 > 0 else BLACK, .9)
    t(V(-.15, .2, .12), V(-.15, .02, .2), .012, GREY)                                                 # side stand (up)
    return m


def wheel():
    m = K.Mesh()
    K.tube(m, "rubber", V(0, 0, -.045), V(0, 0, .045), .30, .30, RUB, .8, 0, 24, False)
    for z in (-.045, .045):                                    # tyre walls (rings as quads)
        for k in range(24):
            a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
            p = [V(.30 * math.cos(a0), .30 * math.sin(a0), z), V(.30 * math.cos(a1), .30 * math.sin(a1), z), V(.24 * math.cos(a1), .24 * math.sin(a1), z), V(.24 * math.cos(a0), .24 * math.sin(a0), z)]
            m.quad("rubber", p, V(0, 0, np.sign(z)), [(0, 0), (1, 0), (1, 1), (0, 1)], RUB, .8)
    K.tube(m, "metal", V(0, 0, -.03), V(0, 0, .03), .24, .24, CHROME, .9, 0, 24)  # rim
    for k in range(12):                                        # spokes
        a = 2 * math.pi * k / 12
        K.tube(m, "metal", V(0, 0, .03 if k % 2 else -.03), V(.23 * math.cos(a), .23 * math.sin(a), 0), .004, .004, CHROME, .9, 0, 4)
    K.tube(m, "metal", V(0, 0, -.06), V(0, 0, .06), .045, .045, GREY, .8, 0, 10, True)   # hub
    return m


out = ROOT / "build/hero/bike"
out.mkdir(parents=True, exist_ok=True)
for nm, m in (("SM_Bike_Body", body()), ("SM_Bike_Wheel", wheel())):
    w = GLBWriter(); w.mesh(nm, m.prims()); w.write(out / f"{nm}.glb")
    print(nm, m.ntris(), "tris")
(out / "layout.json").write_text(json.dumps(dict(origin=[0, 0], meshes=[], corridor=[[0, 0], [1, 0], [1, 1]], line=[[0, 0], [10, 0]], shots={}, cams=[])))
