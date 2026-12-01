"""Unbranded Karachi street vehicles + street trees (own simple designs; replace with better GLBs of the same name any time).
python vehicles.py -> build/hero/vehicles/VH_*.glb   (x = forward, y = up, z = right; origin on the ground, centre)"""
import math, random, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter
import kit as K
OUT = ROOT / "build" / "hero" / "vehicles"; OUT.mkdir(parents=True, exist_ok=True)
for o in OUT.glob("*.glb"): o.unlink()
L = K.lin
BLACK, RUB, CHROME, GLASS = (.02, .02, .02), (.016, .016, .017), L(140, 142, 146), (.02, .024, .028)
V = lambda *a: np.array(a, float)
made = {}

def save(name, m):
    w = GLBWriter(); w.mesh(name, m.prims()); w.write(OUT / f"{name}.glb"); made[name] = m.ntris()

def box(m, mat, x0, x1, y0, y1, z0, z1, col, a=.8):
    f = K.Frame(m, (x0, z1), (x1, z1), (0, 1), 0); f.box(mat, 0, x1 - x0, y0, y1, z0 - z1, 0, col, a, back=True)

def grid(m, rings, matfn, a=.85, crease=.55):
    """rings: list of equal-length point lists (open or closed across); smooth shaded with creases"""
    R = np.array(rings, float); ns, np_ = R.shape[:2]
    q = np.zeros((ns - 1, np_ - 1, 3))
    for i in range(ns - 1):
        for j in range(np_ - 1):
            c = np.cross(R[i + 1, j + 1] - R[i, j], R[i + 1, j] - R[i, j + 1]); l = np.linalg.norm(c); q[i, j] = c / l if l > 1e-9 else 0
    cen = R.reshape(-1, 3).mean(0)
    for i in range(ns - 1):
        for j in range(np_ - 1):
            if not q[i, j].any(): continue
            mid = (R[i, j] + R[i + 1, j + 1]) / 2
            axis = V(mid[0], cen[1], 0)
            if q[i, j] @ (mid - axis) < 0: q[i, j] *= -1
    for i in range(ns - 1):
        for j in range(np_ - 1):
            if not q[i, j].any(): continue
            ns4 = []
            for (a_, b_) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                s = np.zeros(3)
                for di in (-1, 0):
                    for dj in (-1, 0):
                        ii, jj = a_ + di, b_ + dj
                        if 0 <= ii < ns - 1 and 0 <= jj < np_ - 1 and q[ii, jj] @ q[i, j] > crease: s += q[ii, jj]
                ns4.append(s / (np.linalg.norm(s) + 1e-9))
            mat, col = matfn(i, j)
            P = [R[i, j], R[i + 1, j], R[i + 1, j + 1], R[i, j + 1]]
            uv = [(p[0] + p[2] * .3, -p[1] + p[2] * .5) for p in P]
            m.quad(mat, P, np.array(ns4), uv, col, a, .3)

def wheel(m, c, r, w, hub=CHROME, tread=True):
    c = V(*c); k = 20; z = V(0, 0, 1)
    prof = [(r * .55, -w / 2), (r * .88, -w / 2), (r, -w * .32), (r, w * .32), (r * .88, w / 2), (r * .55, w / 2)]
    rings = []
    for i in range(k + 1):
        t = 2 * math.pi * i / k; rings.append([c + V(math.cos(t) * rr, math.sin(t) * rr, zz) for rr, zz in prof])
    for i in range(k):
        for j in range(len(prof) - 1):
            P = [rings[i][j], rings[i + 1][j], rings[i + 1][j + 1], rings[i][j + 1]]
            mid = sum(P) / 4; n = mid - c - z * 0
            n = n * V(1, 1, .9); n /= np.linalg.norm(n); m.quad("rubber", P, n, [(0, 0)] * 4, RUB, .6)
        for s in (-1, 1):
            t0, t1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
            a, b = c + V(math.cos(t0), math.sin(t0), 0) * r * .56 + z * s * w * .38, c + V(math.cos(t1), math.sin(t1), 0) * r * .56 + z * s * w * .38
            m.tri("rim", [c + z * s * w * .46, a, b], z * s, [(0, 0)] * 3, hub, .7)

def carbody(m, st, col, trim=BLACK, glass_rows=True):
    """st: (x, zb, belt, roof, wb, wbelt, wroof, kind) kind: ' ' solid, 'g' glass from this station to the next, 'w' screen (front / rear glass)"""
    rings = []
    for x, zb, be, ro, wb, wl, wr, _ in st:
        h = [(0, zb), (wb * .9, zb), (wb, zb + .1), (wl * 1.01, (zb + be) / 2 + .05), (wl, be - .03), (wl * .985, be), (wr, ro - .07), (wr * .93, ro - .015), (wr * .6, ro), (0, ro + .012)]
        pts = [V(x, y, z) for z, y in h] + [V(x, y, -z) for z, y in h[::-1][1:]]
        rings.append(pts)
    n = len(rings[0])
    def mf(i, j):
        jj = min(j, n - 2 - j); k = st[i][7]
        if k in "gG" and jj == 5: return "glass", GLASS
        if k == "w" and jj >= 5: return "glass", GLASS
        if jj <= 0: return "rubber", BLACK
        if jj == 1: return "paint", tuple(c * .7 for c in col)
        return "paint", col
    grid(m, rings, mf)
    for r, n_ in ((rings[0], V(-1, 0, 0)), (rings[-1], V(1, 0, 0))):
        c = sum(r) / len(r)
        for a, b in zip(r[:-1], r[1:]): m.tri("paint", [c, a, b], n_, [(0, 0)] * 3, col, .7)

def arch(m, x, r, zs, w=.012):
    for s in (-1, 1):
        for k in range(10):
            t0, t1 = math.pi * (k - .6) / 8.8, math.pi * (k + .4) / 8.8
            c = V(x, r * .95, s * (zs + w))
            m.tri("rubber", [c, c + V(math.cos(t0), math.sin(t0), 0) * r * 1.16, c + V(math.cos(t1), math.sin(t1), 0) * r * 1.16], V(0, 0, s), [(0, 0)] * 3, (.008, .008, .008), .4)

def details(m, xf, xr, wz, belt, bump, col, lampy, doors):
    for x0, x1, mat, c in ((xf - .03, xf + .09, "rubber", (.03, .03, .032)), (xr - .09, xr + .03, "rubber", (.03, .03, .032))): box(m, mat, x0, x1, bump, bump + .16, -wz * .98, wz * .98, c)
    for s in (-1, 1):
        box(m, "lamp", xf - .02, xf + .025, lampy, lampy + .15, s * wz * .78 - .13, s * wz * .78 + .13, L(225, 225, 215))
        box(m, "lamp", xf - .03, xf + .02, lampy - .06, lampy - .01, s * wz * .8 - .1, s * wz * .8 + .1, L(220, 120, 40))
        box(m, "lamp", xr - .02, xr + .02, lampy, lampy + .17, s * wz * .84 - .09, s * wz * .84 + .09, L(140, 18, 16))
    box(m, "rubber", xf - .02, xf + .015, lampy - .01, lampy + .14, -wz * .55, wz * .55, (.02, .02, .02))
    for i in range(3): box(m, "rim", xf, xf + .022, lampy + .02 + i * .045, lampy + .035 + i * .045, -wz * .55, wz * .55, CHROME)
    box(m, "plate", xf + .09, xf + .1, bump + .03, bump + .13, -.22, .22, L(230, 226, 200)); box(m, "plate", xr - .1, xr - .09, bump + .03, bump + .13, -.22, .22, L(230, 226, 200))
    for x in doors:
        for s in (-1, 1):
            box(m, "rubber", x - .006, x + .006, .36, belt - .02, s * (wz + .012) - .012, s * (wz + .012) + .004 * s + .006, (.01, .01, .01))
            box(m, "rim", x - .26, x - .12, belt - .12, belt - .085, s * (wz + .02) - .02, s * (wz + .02) + .01, (.03, .03, .03))
    for s in (-1, 1): box(m, "rubber", xr + .5, xf - .5, .5, .56, s * (wz + .015) - .012, s * (wz + .015) + .012, (.025, .025, .026))

def mirrors(m, x, y, z):
    for s in (-1, 1): box(m, "rubber", x - .05, x + .06, y, y + .13, s * z - .09, s * z + .09, (.03, .03, .03))

def hatch(name, col, sedan=False):
    m = K.Mesh(); b = -2.05 if sedan else -1.82
    st = [(b, .40, .70, .72, .68, .70, .62, " "), (b + .05, .30, .84, .86, .74, .76, .68, " ")]
    st += [(b + .12, .26, .90, .93, .76, .785, .70, " "), (-1.42, .24, .92, .96, .77, .79, .68, "w"), (-.98, .22, .92, 1.36, .77, .79, .60, "g")] if sedan else [(b + .16, .24, .92, .98, .77, .785, .68, "w"), (-1.30, .22, .92, 1.36, .77, .79, .62, "g")]
    st += [(-.52, .22, .92, 1.385, .77, .79, .61, " "), (-.44, .22, .92, 1.385, .77, .79, .61, "g"), (.30, .22, .91, 1.35, .77, .79, .60, "w"), (.86, .22, .90, .93, .77, .79, .70, " "), (1.55, .24, .84, .865, .76, .775, .66, " "), (1.74, .28, .78, .80, .74, .75, .62, " "), (1.79, .38, .70, .715, .70, .70, .58, " ")]
    carbody(m, st, col)
    for x in (-1.12, 1.16):
        arch(m, x, .29, .785)
        for s in (-1, 1): wheel(m, (x, .285, s * .70), .285, .17)
    details(m, 1.79, b, .75, .92, .33, col, .56, (-.48, .40)); mirrors(m, .52, .95, .90); save(name, m)

def pickup(name, col):
    m = K.Mesh()
    st = [(-.55, .45, 1.02, 1.02, .78, .80, .74, " "), (-.54, .40, 1.05, 1.60, .78, .80, .66, "w"), (-.46, .38, 1.05, 1.66, .78, .80, .66, "g"), (.42, .36, 1.04, 1.62, .78, .80, .64, "w"), (.98, .36, 1.02, 1.05, .78, .80, .72, " "), (1.85, .38, .94, .965, .77, .79, .68, " "), (2.02, .42, .86, .875, .75, .76, .64, " ")]
    carbody(m, st, col)
    for s in (-1, 1):
        box(m, "paint", -2.2, -.58, .55, 1.0, s * .78 - .03, s * .78 + .03, col); box(m, "paint", -2.2, -.58, .98, 1.03, s * .78 - .045, s * .78 + .045, tuple(c * .8 for c in col))
        for x in (-2.1, -1.65, -1.2, -.75): box(m, "rim", x, x + .035, 1.03, 1.42, s * .76 - .02, s * .76 + .02, (.04, .04, .045))
        for y in (1.2, 1.4): box(m, "rim", -2.12, -.7, y, y + .03, s * .76 - .015, s * .76 + .015, (.04, .04, .045))
    box(m, "paint", -2.24, -2.18, .55, 1.0, -.78, .78, col); box(m, "paint", -2.2, -.58, .5, .56, -.78, .78, tuple(c * .6 for c in col)); box(m, "rubber", -2.2, 1.7, .34, .5, -.42, .42, BLACK)
    for x in (-1.45, 1.30):
        arch(m, x, .33, .80)
        for s in (-1, 1): wheel(m, (x, .33, s * .70), .33, .2)
    details(m, 2.02, -2.24, .76, 1.04, .42, col, .62, (.40,)); mirrors(m, .62, 1.08, .93)
    r = random.Random(name)
    for _ in range(r.randint(0, 9)): x, z = r.uniform(-2, -.9), r.uniform(-.55, .4); h = r.uniform(.25, .5); box(m, "fabric", x, x + r.uniform(.3, .5), .56, .56 + h, z, z + .35, r.choice(K.CLOTH + [L(186, 150, 100)] * 4))
    save(name, m)

def van(name, col, stripe):
    m = K.Mesh()
    st = [(-2.1, .42, .95, 1.80, .78, .80, .70, "w"), (-2.06, .34, 1.02, 1.90, .80, .82, .72, "g"), (-1.35, .30, 1.02, 1.93, .81, .83, .72, " "), (-1.26, .30, 1.02, 1.93, .81, .83, .72, "g"), (-.35, .30, 1.02, 1.93, .81, .83, .72, " "), (-.26, .30, 1.02, 1.93, .81, .83, .72, "g"), (.62, .30, 1.02, 1.90, .81, .83, .71, " "), (.70, .30, 1.02, 1.88, .81, .83, .70, "g"), (1.25, .30, 1.01, 1.74, .81, .82, .68, "w"), (1.72, .32, .98, 1.02, .80, .81, .72, " "), (1.98, .36, .78, .80, .77, .78, .66, " "), (2.02, .46, .70, .71, .74, .74, .62, " ")]
    carbody(m, st, col)
    for s in (-1, 1): box(m, "paint", -2.0, 1.6, .72, .84, s * .822 - .01, s * .822 + .01, stripe)
    for x in (-1.35, 1.30):
        arch(m, x, .31, .82)
        for s in (-1, 1): wheel(m, (x, .31, s * .73), .31, .19)
    details(m, 2.02, -2.1, .79, 1.0, .38, col, .56, (-.3, .66)); mirrors(m, 1.3, 1.12, .96)
    for z in (-.5, .5): box(m, "rim", -1.8, .7, 1.99, 2.03, z - .02, z + .02, (.05, .05, .05))
    for x in (-1.6, -.8, 0, .6): box(m, "rim", x, x + .04, 1.92, 2.03, -.52, .52, (.05, .05, .05))
    save(name, m)

def rickshaw(name, col, roof):
    m = K.Mesh(); gold = L(200, 150, 50)
    st = [(.35, .30, .78, .80, .58, .60, .58, " "), (.62, .30, .84, .86, .52, .55, .52, " "), (.95, .36, .88, .90, .36, .42, .38, " "), (1.18, .46, .82, .84, .22, .28, .24, " "), (1.27, .56, .72, .73, .12, .16, .12, " ")]
    carbody(m, st, col)
    box(m, "paint", -1.25, .4, .26, .36, -.60, .60, tuple(c * .6 for c in col)); box(m, "paint", -1.28, -.45, .36, .80, -.62, .62, col); box(m, "paint", -1.30, -1.22, .78, 1.0, -.62, .62, col)
    box(m, "fabric", -1.15, -.55, .80, .92, -.54, .54, L(120, 30, 34)); box(m, "fabric", -1.2, -1.06, .92, 1.35, -.54, .54, L(120, 30, 34)); box(m, "fabric", .0, .3, .62, .72, -.3, .3, (.03, .03, .03))
    for s in (-1, 1):
        for a, b in ((V(.62, .86, s * .52), V(.40, 1.62, s * .50)), (V(-.35, .8, s * .60), V(-.35, 1.62, s * .54)), (V(-1.24, .95, s * .60), V(-1.2, 1.60, s * .52))): K.tube(m, "rim", a, b, .022, .022, (.04, .04, .045), .7, 0, 8)
        box(m, "paint", -.45, .35, .36, .62, s * .60 - .015, s * .60 + .015, col)
        for k in range(8): x = -1.2 + k * .2; box(m, "paint", x, x + .13, .44, .56, s * .625 - .006, s * .625 + .006, (gold, L(190, 40, 40), L(40, 110, 70))[k % 3])
        for k in range(6): x = -1.15 + k * .3; m.tri("fabric", [V(x, 1.5, s * .57), V(x + .2, 1.5, s * .57), V(x + .1, 1.38, s * .58)], V(0, 0, s), [(0, 0)] * 3, (L(200, 60, 50), gold, L(60, 130, 80))[k % 3], .9)
    m.quad("glass", [V(.62, .88, -.48), V(.62, .88, .48), V(.43, 1.52, .46), V(.43, 1.52, -.46)], V(.95, .3, 0), [(0, 0)] * 4, GLASS, .9)
    rings = []
    for x, h, w in ((-1.34, 1.30, .57), (-1.30, 1.56, .58), (-1.0, 1.66, .58), (-.2, 1.69, .58), (.40, 1.64, .55), (.56, 1.56, .52)): rings.append([V(x, h - .16, w)] + [V(x, h - .16 + .16 * math.sin(t), w * math.cos(t)) for t in np.linspace(.25, math.pi - .25, 9)] + [V(x, h - .16, -w)])
    grid(m, rings, lambda i, j: ("fabric", roof)); R0 = rings[0]; box(m, "fabric", -1.36, -1.30, .98, 1.42, -.56, .56, roof)
    wheel(m, (.98, .21, 0), .21, .1)
    for s in (-1, 1): wheel(m, (-.85, .21, s * .55), .21, .11)
    box(m, "paint", .78, 1.16, .30, .46, -.09, .09, col); K.tube(m, "rim", V(.45, .95, -.34), V(.45, .95, .34), .018, .018, BLACK, .8, 0, 8)
    box(m, "lamp", 1.2, 1.29, .62, .76, -.08, .08, L(230, 228, 214))
    for s in (-1, 1): box(m, "lamp", -1.31, -1.28, .6, .7, s * .5 - .06, s * .5 + .06, L(150, 18, 16)); box(m, "rubber", .5, .58, 1.05, 1.17, s * .66 - .07, s * .66 + .07, BLACK)
    box(m, "plate", -1.32, -1.3, .42, .54, -.2, .2, L(228, 224, 200)); save(name, m)

def bike(name, col):
    m = K.Mesh(); tb = lambda a, b, r, c=BLACK, mt="rim", k=7: K.tube(m, mt, V(*a), V(*b), r, r, c, .8, 0, k)
    for x in (-.62, .62):
        c = V(x, .29, 0); k = 22
        for i in range(k):
            t0, t1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k; d = lambda t, r: c + V(math.cos(t), math.sin(t), 0) * r
            K.tube(m, "rubber", d(t0, .265), d(t1, .265), .032, .032, RUB, .6, 0, 6); K.tube(m, "rim", d(t0, .225), d(t1, .225), .012, .012, CHROME, .8, 0, 4)
            if i % 2 == 0: K.tube(m, "rim", c, d(t0, .225), .003, .003, CHROME, .8, 0, 3)
        tb((x, .29, -.07), (x, .29, .07), .03, CHROME)
    for s in (-1, 1):
        tb((.62, .29, s * .075), (.40, .86, s * .075), .022, CHROME); tb((-.62, .29, s * .08), (-.45, .66, s * .09), .022, CHROME); tb((-.62, .29, s * .06), (-.05, .32, s * .06), .016)
        tb((.40, .86, 0), (.33, .98, s * .14), .012, CHROME); tb((.33, .98, s * .14), (.24, .97, s * .34), .012, CHROME); tb((.28, .975, s * .24), (.24, .97, s * .36), .017, BLACK)
        tb((.33, .98, s * .2), (.36, 1.16, s * .27), .005, CHROME); box(m, "rim", .35, .365, 1.13, 1.2, s * .28 - .05, s * .28 + .05, (.03, .03, .03)); tb((-.02, .28, s * .06), (-.02, .28, s * .25), .012, BLACK)
    tb((.40, .86, 0), (.36, .62, 0), .03); tb((.36, .62, 0), (-.1, .40, 0), .024); tb((.38, .76, 0), (-.35, .66, 0), .026); tb((-.35, .66, 0), (-.1, .36, 0), .022)
    rings = []
    for x, h, w in ((-.10, .05, .06), (-.02, .11, .10), (.12, .14, .125), (.26, .12, .11), (.34, .05, .06)): rings.append([V(x, .78 + h * math.sin(t) * (1 if math.sin(t) > 0 else .7), w * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 15)])
    grid(m, rings, lambda i, j: ("paint", col if j not in (0, 6, 7, 13) else tuple(c * .4 + .3 for c in col)), crease=.2)
    rings = []
    for x, y, w in ((-.72, .80, .07), (-.66, .83, .11), (-.3, .80, .125), (-.12, .80, .10), (-.06, .82, .07)): rings.append([V(x, y + .05 * math.sin(t), w * math.cos(t)) for t in np.linspace(0, 2 * math.pi, 13)])
    grid(m, rings, lambda i, j: ("rubber", (.022, .02, .02)), crease=.2)
    for s in (-1, 1): box(m, "paint", -.42, -.12, .52, .70, s * .085 - .012, s * .085 + .012, col)
    box(m, "rim", -.16, .20, .26, .42, -.1, .1, L(120, 122, 124)); K.tube(m, "rim", V(.10, .36, 0), V(.26, .56, 0), .075, .07, L(110, 112, 114), .7, 0, 10, True)
    tb((.22, .5, .06), (.22, .24, .10), .02, CHROME); tb((.22, .24, .10), (-.35, .25, .12), .02, CHROME); tb((-.35, .25, .12), (-.82, .30, .13), .035, CHROME, "rim", 9)
    for x0, sgn in ((.62, 1), (-.62, -1)):
        for k in range(8):
            t0, t1 = math.pi * (.15 + k * .085), math.pi * (.15 + (k + 1) * .085)
            if sgn < 0: t0, t1 = math.pi * (.3 + k * .085), math.pi * (.3 + (k + 1) * .085)
            p = lambda t, z: V(x0 + .325 * math.cos(t), .29 + .325 * math.sin(t), z); n = V(math.cos((t0 + t1) / 2), math.sin((t0 + t1) / 2), 0); m.quad("paint", [p(t0, -.06), p(t1, -.06), p(t1, .06), p(t0, .06)], n, [(0, 0)] * 4, col, .8)
    K.tube(m, "lamp", V(.42, .86, 0), V(.50, .86, 0), .08, .085, L(226, 226, 218), .9, 0, 14, True); box(m, "lamp", -.86, -.80, .64, .72, -.06, .06, L(150, 18, 16)); box(m, "plate", -.9, -.88, .46, .6, -.1, .1, L(228, 224, 200)); box(m, "plate", .72, .735, .52, .6, -.12, .12, L(228, 224, 200))
    tb((.0, .26, -.1), (-.06, .0, -.26), .014, BLACK); save(name, m)

def tree(name, seed, H, R, dusty):
    m = K.Mesh(); r = random.Random(seed); tips = []
    def branch(p, d, l, rad, lvl):
        d = d / np.linalg.norm(d); n = 3; q = p
        for i in range(n):
            d2 = d + V(r.uniform(-.16, .16), r.uniform(-.05, .12), r.uniform(-.16, .16)); d2 /= np.linalg.norm(d2); e = q + d2 * l / n; r1 = rad * (1 - .3 * (i + 1) / n)
            K.tube(m, "wood", q, e, rad * (1 - .3 * i / n), r1, L(96, 80, 64), .55, seed % 1 + .1, 9 if lvl == 0 else 6); q, d = e, d2
        if lvl >= 3: tips.append(q); return
        for k in range(r.randint(3, 4) if lvl else 5):
            t = 2 * math.pi * (k + r.uniform(-.25, .25)) / (4 if lvl else 5); up = r.uniform(.45, .95)
            branch(q, V(math.cos(t), up, math.sin(t)), l * r.uniform(.55, .74), rad * .58, lvl + 1)
        if lvl: tips.append(q)
    branch(V(0, -.1, 0), V(r.uniform(-.12, .12), 1, r.uniform(-.12, .12)), H * .34, .02 * H + .03, 0)
    P = np.array(tips); c = P.mean(0)
    g = [L(62, 84, 44), L(78, 96, 50), L(54, 72, 40), L(92, 104, 62)] if not dusty else [L(94, 100, 66), L(84, 92, 60), L(106, 108, 76)]
    for p in tips:
        for _ in range(5):
            q = p + V(r.gauss(0, .42), r.gauss(0, .34), r.gauss(0, .42)); s = r.uniform(.42, .72) * R; h_ = r.choice((0, .5))
            a = V(r.gauss(0, 1), r.gauss(0, .25), r.gauss(0, 1)); a /= np.linalg.norm(a); b = V(r.gauss(0, .45), 1, r.gauss(0, .45)); b -= a * (a @ b); b /= np.linalg.norm(b)
            o = q - c + V(0, .5, 0); o /= np.linalg.norm(o)
            m.quad("foliage", [q - a * s - b * s, q + a * s - b * s, q + a * s + b * s, q - a * s + b * s], np.tile(o, (4, 1)), [(h_, 1), (h_ + .5, 1), (h_ + .5, 0), (h_, 0)], r.choice(g), 1)
    save(name, m)

for i, c in enumerate(((198, 196, 188), (134, 44, 40), (70, 92, 118), (150, 146, 132))): hatch(f"VH_Hatch{i}", L(*c))
for i, c in enumerate(((208, 206, 198), (52, 74, 62))): hatch(f"VH_Sedan{i}", L(*c), True)
for i, c in enumerate(((66, 96, 124), (196, 190, 176))): pickup(f"VH_Pickup{i}", L(*c))
for i, (c, s) in enumerate((((212, 210, 202), (60, 100, 150)), ((188, 174, 140), (140, 50, 40)))): van(f"VH_Van{i}", L(*c), L(*s))
for i, (c, s) in enumerate((((40, 104, 72), (24, 24, 24)), ((206, 160, 40), (26, 26, 26)), ((44, 84, 140), (30, 30, 34)))): rickshaw(f"VH_Rickshaw{i}", L(*c), L(*s))
for i, c in enumerate(((150, 28, 26), (24, 24, 26), (30, 60, 120))): bike(f"VH_Bike{i}", L(*c))
tree("VH_TreeNeem0", 3, 8.2, 1.0, False); tree("VH_TreeNeem1", 8, 6.8, .95, True); tree("VH_TreeBanyan", 15, 9.4, 1.15, False)
print(made)
