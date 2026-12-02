"""Generic light helicopter for the H key (fictional livery, no real make copied).
Three meshes, same frame (metres, x = nose, y = up, z = right side; cabin centre at the origin, skids at y = -1.5):
  SM_Heli_Body       fuselage, glass, tail boom, fin, skids, mast
  SM_Heli_Rotor      4-blade main rotor around its own hub (spins about y)       -> hub sits at HUB
  SM_Heli_TailRotor  2-blade tail rotor around its own hub (spins about z)       -> hub sits at TAIL
Output: build/hero/heli/*.glb (+ layout.json so hero_import.py can bring them in)."""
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

WHITE, BLUE, DARK, GLASS = lin(236, 238, 240), lin(28, 56, 112), lin(46, 48, 52), lin(40, 60, 70)
HUB, TAIL = (0.2, 1.55, 0.0), (-8.05, 0.78, 0.36)


def loft(m, stations, mat_of, k=20):
    """fuselage from elliptic stations (x, y_centre, half_height, half_width); mat_of(x, angle) -> (mat, col)"""
    rings = []
    for x, yc, hh, hw in stations:
        rings.append([np.array([x, yc + hh * math.sin(2 * math.pi * j / k), hw * math.cos(2 * math.pi * j / k)]) for j in range(k)])
    for a, b in zip(range(len(rings) - 1), range(1, len(rings))):
        for j in range(k):
            j2 = (j + 1) % k
            p = [rings[a][j], rings[b][j], rings[b][j2], rings[a][j2]]
            c = sum(p) / 4
            n = c - np.array([c[0], stations[a][1], 0.0]); n /= np.linalg.norm(n) + 1e-9
            ang = math.atan2(c[1] - stations[a][1], c[2])
            mat, col = mat_of(c[0], ang, c[1])
            m.quad(mat, p, n, [(c[0], j * .3), (c[0] + .3, j * .3), (c[0] + .3, j * .3 + .3), (c[0], j * .3 + .3)], col, .95)
    for idx, sgn in ((0, 1), (len(rings) - 1, -1)):             # close the nose and tail ends
        ctr = np.array([stations[idx][0], stations[idx][1], 0.0])
        for j in range(k):
            m.tri("paint", [ctr, rings[idx][j], rings[idx][(j + 1) % k]], np.array([sgn * 1.0, 0, 0]), [(0, 0), (1, 0), (0, 1)], WHITE, .95)


def body():
    m = K.Mesh()

    def mat_of(x, ang, y):
        if x > .55 and y > -.25 and not (abs(ang - math.pi / 2) < .25 and x < 1.3):   # wrap-round windscreen, a roof strip
            return "glass", GLASS
        if -.65 < y < -.35:
            return "paint", BLUE                                                        # livery stripe
        return "paint", WHITE
    loft(m, [(2.35, -.15, .12, .1), (2.1, -.1, .62, .55), (1.6, -.02, .98, .88), (.8, .05, 1.1, .98), (-.2, .08, 1.08, .98),
             (-1.1, .12, .92, .82), (-1.8, .25, .55, .45)], mat_of)
    up = np.array([0, 1.0, 0])
    K.tube(m, "paint", np.array([-1.7, .3, 0]), np.array([-8.0, .55, 0]), .42, .16, WHITE, .95, 0, 12)     # tail boom
    K.tube(m, "paint", np.array([-4.5, .43, 0]), np.array([-6.3, .5, 0]), .32, .21, BLUE, .95, 0, 12)      # boom stripe
    f = K.Frame(m, (-8.4, 0.02), (-7.4, 0.02), (0, 1), 0)                                                   # vertical fin
    m.quad("paint", [np.array([-8.45, .4, .02]), np.array([-7.55, .4, .02]), np.array([-8.0, 1.75, .02]), np.array([-8.6, 1.75, .02])], np.array([0, 0, 1.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], BLUE, .95)
    m.quad("paint", [np.array([-8.45, .4, -.02]), np.array([-7.55, .4, -.02]), np.array([-8.0, 1.75, -.02]), np.array([-8.6, 1.75, -.02])], np.array([0, 0, -1.0]), [(0, 0), (1, 0), (1, 1), (0, 1)], BLUE, .95)
    for s in (1, -1):                                                                                        # horizontal stabiliser
        m.quad("paint", [np.array([-6.9, .52, 0]), np.array([-6.3, .52, 0]), np.array([-6.5, .52, s * 1.2]), np.array([-6.95, .52, s * 1.2])], up, [(0, 0), (1, 0), (1, 1), (0, 1)], WHITE, .95)
        m.quad("paint", [np.array([-6.9, .5, 0]), np.array([-6.3, .5, 0]), np.array([-6.5, .5, s * 1.2]), np.array([-6.95, .5, s * 1.2])], -up, [(0, 0), (1, 0), (1, 1), (0, 1)], WHITE, .95)
    for s in (1, -1):                                                                                        # skids + struts
        K.tube(m, "metal", np.array([1.9, -1.32, s * 1.15]), np.array([-1.7, -1.5, s * 1.15]), .06, .06, DARK, .8, 0, 8)
        K.tube(m, "metal", np.array([2.25, -1.1, s * 1.15]), np.array([1.9, -1.32, s * 1.15]), .06, .06, DARK, .8, 0, 8)
        for x in (1.0, -.9):
            K.tube(m, "metal", np.array([x, -.65, s * .7]), np.array([x - .1, -1.45, s * 1.15]), .05, .05, DARK, .8, 0, 8)
    K.tube(m, "metal", np.array([.2, 1.05, 0]), np.array([.2, 1.5, 0]), .14, .1, DARK, .8, 0, 10, True)    # mast
    K.tube(m, "paint", np.array([1.0, 1.0, 0]), np.array([-1.3, .95, 0]), .45, .38, WHITE, .95, 0, 12, True)   # engine cowling
    for s in (1, -1):                                                                                        # nav lights
        K.tube(m, "glow", np.array([-6.6, .52, s * 1.2]), np.array([-6.6, .52, s * 1.27]), .05, .05, lin(255, 40, 30) if s < 0 else lin(40, 255, 80), 1, 0, 6, True)
    return m


def blades(n, length, chord, hub_r):
    m = K.Mesh()
    up = np.array([0, 1.0, 0])
    for i in range(n):
        a = 2 * math.pi * i / n
        d = np.array([math.cos(a), 0, math.sin(a)]); t = np.array([-d[2], 0, d[0]])
        p0, p1 = d * hub_r, d * length
        for y, nn in ((.03, up), (-.03, -up)):
            m.quad("metal", [p0 - t * chord / 2 + up * y, p1 - t * chord / 2 + up * y, p1 + t * chord / 2 + up * y, p0 + t * chord / 2 + up * y], nn,
                   [(0, 0), (length, 0), (length, chord), (0, chord)], DARK, .8)
        m.quad("paint", [p1 - t * chord / 2 + up * .031, p1 - t * chord / 2 - d * .35 + up * .031, p1 + t * chord / 2 - d * .35 + up * .031, p1 + t * chord / 2 + up * .031], up, [(0, 0), (1, 0), (1, 1), (0, 1)], lin(230, 180, 30), .8)   # yellow tips
    K.tube(m, "metal", np.array([0, -.12, 0]), np.array([0, .12, 0]), hub_r, hub_r * .8, DARK, .8, 0, 10, True)
    return m


def tail_blades():
    m = blades(2, .78, .14, .09)
    # turn the disc into the x-y plane (spins about z)
    for store in (m.q, m.t):
        for mat in store:
            new = []
            for p, n, uv, col, a, seed in store[mat]:
                p = np.asarray(p)[:, [0, 2, 1]]
                n = np.asarray(n)[..., [0, 2, 1]]
                new.append((p, n, uv, col, a, seed))
            store[mat] = new
    return m


out = ROOT / "build/hero/heli"
out.mkdir(parents=True, exist_ok=True)
for nm, m in (("SM_Heli_Body", body()), ("SM_Heli_Rotor", blades(4, 5.3, .32, .28)), ("SM_Heli_TailRotor", tail_blades())):
    w = GLBWriter(); w.mesh(nm, m.prims()); w.write(out / f"{nm}.glb")
    print(nm, m.ntris(), "tris")
(out / "layout.json").write_text(json.dumps(dict(origin=[0, 0], meshes=[], corridor=[[0, 0], [1, 0], [1, 1]], hub=HUB, tail=TAIL,
                                                  line=[[0, 0], [10, 0]], shots={}, cams=[])))
