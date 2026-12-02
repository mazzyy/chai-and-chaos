"""Roadside snack kiosk (after the owner's reference image; TRELLIS could not export this shape):
green corrugated steel box ~1.6 x 1.5 m, 2.3 m tall, sloped corrugated roof with overhang, front flap propped open as an
awning, lower counter flap folded down, empty shelves inside, steel base frame on feet. -> build/hero/props/cl-kiosk.glb"""
import sys, random
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/unreal"), str(ROOT / "tools/hero")]
from export_for_unreal import GLBWriter
import kit as K, villa_kit as VK
from kit import lin, tube
m = K.Mesh(); rng = random.Random(4)
G, GD, RUST, WOOD = lin(52, 120, 70), lin(34, 84, 48), lin(120, 76, 50), lin(170, 150, 120)
W, D, H0, H1 = 1.8, 1.5, 0.12, 2.4                     # width (x), depth (z, front at z=0 facing -z), floor, top
pf = VK.PF((-W / 2, 0), (1, 0), (0, 1), 0)              # u along the front, v into the kiosk
def corrugated(f, u0, u1, v0, v1, w, col, a=.6, pitch=.12):
    f.rect("metal", u0, u1, v0, v1, w, col, a)
    u = u0 + pitch / 2
    while u < u1 - .03:                                  # ribs
        f.box("metal", u - .015, u + .015, v0, v1, w, w + .025, tuple(c * .92 for c in col), a)
        u += pitch
for side in ("left", "right", "back"):                  # walls: outside corrugated, inside plain
    f = pf.face(m, side, 0, W, 0, D)
    corrugated(f, 0, f.L, H0, H1, 0, G, .55)
    g = pf.face(m, side, .03, W - .03, .03, D - .03); g.rect("metal", 0, g.L, H0, H1, 0, lin(196, 196, 188), .6)
    f.box("metal", 0, f.L, H0, H0 + .08, 0, .03, RUST, .4)          # rust line at the foot
f = pf.face(m, "front", 0, W, 0, D)
corrugated(f, 0, W, H0, 1.0, 0, G, .55)                 # front below the counter
f.box("metal", 0, W, 2.05, H1, 0, .03, G, .55)          # band above the opening
for u0, u1 in ((0, .1), (W - .1, W)):                  # corner posts
    f.box("metal", u0, u1, H0, H1, 0, .04, GD, .6)
f.box("metal", -.02, W + .02, H1 - .12, H1, 0, .04, GD, .6)
f.box("metal", -.02, W + .02, 1.0, 1.04, -.02, .45, lin(200, 202, 198), .5)          # counter flap (steel)
for u in (.12, W - .12):
    f.rod("metal", (u, .72, .02), (u, 1.0, .42), .015, GD, .6)
pf.flat(m, "metal", .03, W - .03, .03, D - .03, H0 + .01, lin(150, 150, 146), .5)
for y in (1.3, 1.62, 1.94):                             # empty shelves inside the back wall
    pf.box(m, "metal", .12, W - .12, D - .38, D - .05, y, y + .03, lin(200, 200, 194), .5)
for k in range(3):                                      # a few leftover tins / jars
    u = rng.uniform(.25, W - .3); pf.box(m, "plastic", u, u + .12, D - .3, D - .18, 1.28, 1.28 + rng.uniform(.12, .2), lin(*rng.choice(((200, 60, 40), (240, 200, 60), (230, 230, 220)))), .7)
# awning flap: hinged at the top, propped up and out at ~60 deg on two struts
hy, ang = 2.05, np.radians(80)
tip = np.array([0, hy + .95 * np.sin(np.radians(90) - ang) * 0 + .6 * np.cos(ang), -.6 * np.sin(ang)])
P = lambda u, y, z: np.array([-W / 2 + u, y, z])
p = [P(-.03, hy, 0), P(W + .03, hy, 0), P(W + .03, hy + .6 * np.cos(ang), -.6 * np.sin(ang)), P(-.03, hy + .6 * np.cos(ang), -.6 * np.sin(ang))]
for s, col in ((1, G), (-1, GD)):
    n = np.cross(p[1] - p[0], p[3] - p[0]); n = n / np.linalg.norm(n) * s
    m.quad("metal", p if s > 0 else p[::-1], n, [(0, 0), (1, 0), (1, 1), (0, 1)], col, .55, 0)
for u in (.1, W - .1):
    tube(m, "metal", P(u, 1.45, -.03), P(u, hy + .6 * np.cos(ang) - .02, -.6 * np.sin(ang) + .02), .015, .015, GD, .6, 0, 4)
# roof: sloped corrugated sheet, overhang all round, lower at the back
r = [P(-.12, H1 + .18, -.15), P(W + .12, H1 + .18, -.15), P(W + .12, H1 + .02, D + .15), P(-.12, H1 + .02, D + .15)]
n = np.cross(r[1] - r[0], r[3] - r[0]); n /= np.linalg.norm(n)
if n[1] < 0: n = -n
m.quad("metal", r, n, [(0, 0), (1, 0), (1, 1), (0, 1)], lin(150, 152, 148), .5, 0)
m.quad("metal", [q - np.array([0, .02, 0]) for q in r][::-1], -n, [(0, 0)] * 4, lin(120, 122, 118), .5, 0)
for k in range(15):                                     # roof ribs
    u = -.1 + k * (W + .2) / 14
    tube(m, "metal", P(u, H1 + .2, -.15), P(u, H1 + .04, D + .15), .012, .012, lin(140, 142, 138), .5, 0, 3)
# steel base frame on four feet
pf.box(m, "metal", -.03, W + .03, -.03, D + .03, H0 - .08, H0, RUST, .4)
for u, v in ((.05, .05), (W - .05, .05), (.05, D - .05), (W - .05, D - .05)):
    c = pf.P(u, v, 0); tube(m, "metal", c, c + np.array([0, H0 - .08, 0]), .04, .04, RUST, .4, 0, 6)
w = GLBWriter(); w.mesh("SM_ClKiosk", m.prims()); w.write(ROOT / "build/hero/props/cl-kiosk.glb"); print("kiosk", m.ntris(), "tris")
