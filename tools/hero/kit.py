"""Saddar building kit: real geometry for hero streets (recessed windows, balconies, shops, parapets).
Mesh space: metres, x = east, y = up, z = south (same as the map chunks). Vertex data:
  uv0 = metres on the surface (material divides by its tile size)     uv1 = (height above ground, building seed)
  colour rgb = paint tint (linear), a = cleanliness (1 clean .. 0 filthy)"""
import math
import random

import numpy as np


def lin(r, g, b):
    return tuple(((c / 255) / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in (r, g, b))


class Trim(tuple):
    """colour of mouldings: on photo walls (own colour baked in) they switch to neutral plaster"""


PHOTO = {"wpink", "wteal", "wochre", "wcream", "wconc"}


class Mesh:
    def __init__(self):
        self.q = {}            # material -> list of (4 points, normal, 4 uv, seed, col)
        self.t = {}

    def quad(self, mat, p, n, uv, col=(1, 1, 1), a=1.0, seed=0.0):
        if mat in PHOTO and isinstance(col, Trim):
            mat = "plaster"
        p = np.asarray(p, float)
        c = np.cross(p[1] - p[0], p[2] - p[0])
        if c @ c < 1e-14:
            c = np.cross(p[2] - p[0], p[3] - p[0])
        nn = np.asarray(n)                                   # one normal, or one per corner
        if c @ (nn.mean(0) if nn.ndim == 2 else nn) < 0:
            p, uv = p[::-1], uv[::-1]
            n = nn[::-1] if nn.ndim == 2 else n
        self.q.setdefault(mat, []).append((p, n, uv, col, a, seed))

    def tri(self, mat, p, n, uv, col=(1, 1, 1), a=1.0, seed=0.0):
        if mat in PHOTO and isinstance(col, Trim):
            mat = "plaster"
        p = np.asarray(p, float)
        if np.cross(p[1] - p[0], p[2] - p[0]) @ np.asarray(n) < 0:
            p, uv = p[::-1], uv[::-1]
        self.t.setdefault(mat, []).append((p, n, uv, col, a, seed))

    def ntris(self):
        return sum(len(v) * 2 for v in self.q.values()) + sum(len(v) for v in self.t.values())

    def prims(self):
        out = []
        for mat in sorted(set(self.q) | set(self.t)):
            P, N, U, V, K, I = [], [], [], [], [], []
            b = 0
            for src, k in ((self.q.get(mat, []), 4), (self.t.get(mat, []), 3)):
                for p, n, uv, col, a, seed in src:
                    P.append(p); N.append(n if np.ndim(n) == 2 else np.tile(n, (k, 1))); U.append(np.asarray(uv, float))
                    V.append(np.column_stack([p[:, 1], np.full(k, seed)]))
                    K.append(np.tile([*col, a], (k, 1)))
                    I.extend([b, b + 1, b + 2, b, b + 2, b + 3] if k == 4 else [b, b + 1, b + 2])
                    b += k
            out.append(dict(pos=np.concatenate(P), nrm=np.concatenate(N), uv0=np.concatenate(U), uv1=np.concatenate(V),
                            col=np.clip(np.concatenate(K), 0, 1).astype(np.float32), idx=np.array(I), material=(mat, {"doubleSided": mat in ("fabric", "glass")})))
        return out


class Frame:
    """Facade frame: u along the wall, v up, w outward."""

    def __init__(self, m, a, b, n, seed):
        self.m, self.a = m, np.array([a[0], 0.0, a[1]])
        d = np.array([b[0] - a[0], 0.0, b[1] - a[1]])
        self.L = float(np.linalg.norm(d))
        self.d, self.n, self.up, self.seed = d / self.L, np.array([n[0], 0.0, n[1]]), np.array([0.0, 1, 0]), seed

    def P(self, u, v, w):
        return self.a + self.d * u + self.up * v + self.n * w

    def rect(self, mat, u0, u1, v0, v1, w, col, a=1.0, uv=None):
        if u1 - u0 < 1e-3 or v1 - v0 < 1e-3:
            return
        p = [self.P(u0, v0, w), self.P(u1, v0, w), self.P(u1, v1, w), self.P(u0, v1, w)]
        self.m.quad(mat, p, self.n, uv or [(u0, -v0), (u1, -v0), (u1, -v1), (u0, -v1)], col, a, self.seed)

    def box(self, mat, u0, u1, v0, v1, w0, w1, col, a=1.0, back=False, top=True, bottom=True):
        P, m, s = self.P, self.m, self.seed
        self.rect(mat, u0, u1, v0, v1, w1, col, a)
        for u, n in ((u0, -self.d), (u1, self.d)):
            m.quad(mat, [P(u, v0, w0), P(u, v0, w1), P(u, v1, w1), P(u, v1, w0)], n, [(w0, -v0), (w1, -v0), (w1, -v1), (w0, -v1)], col, a, s)
        if top:
            m.quad(mat, [P(u0, v1, w0), P(u1, v1, w0), P(u1, v1, w1), P(u0, v1, w1)], self.up, [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, a * .75, s)
        if bottom:
            m.quad(mat, [P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1)], -self.up, [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, a * .5, s)
        if back:
            m.quad(mat, [P(u0, v0, w0), P(u1, v0, w0), P(u1, v1, w0), P(u0, v1, w0)], -self.n, [(u0, -v0), (u1, -v0), (u1, -v1), (u0, -v1)], col, a, s)

    def wall(self, mat, u0, u1, v0, v1, holes, col, w=0.0, a=1.0):
        """Wall strip with rectangular or arched openings [(a, b, va, vb, arch)]; adds the reveals."""
        x = u0
        for ha, hb, va, vb, arch in sorted(holes):
            self.rect(mat, x, ha, v0, v1, w, col, a)
            self.rect(mat, ha, hb, v0, va, w, col, a * .9)
            self.rect(mat, ha, hb, vb, v1, w, col, a)
            D = 0.24
            P, n, s = self.P, self.n, self.seed
            r = (hb - ha) / 2 if arch else 0.0
            rise = r if arch == 1 else r * 1.25 if arch == 2 else 0.0
            sp = vb - rise
            for u, nn in ((ha, self.d), (hb, -self.d)):
                self.m.quad(mat, [P(u, va, w - D), P(u, va, w), P(u, sp, w), P(u, sp, w - D)], nn, [(0, -va), (D, -va), (D, -sp), (0, -sp)], col, a * .7, s)
            self.m.quad(mat, [P(ha, va, w - D), P(hb, va, w - D), P(hb, va, w), P(ha, va, w)], self.up, [(ha, 0), (hb, 0), (hb, D), (ha, D)], col, a * .5, s)
            if not arch:
                self.m.quad(mat, [P(ha, vb, w - D), P(hb, vb, w - D), P(hb, vb, w), P(ha, vb, w)], -self.up, [(ha, 0), (hb, 0), (hb, D), (ha, D)], col, a * .5, s)
            else:
                K, pts = 12, []
                for k in range(K + 1):
                    t = math.pi * k / K
                    cu, sv = math.cos(t), math.sin(t)
                    if arch == 2:                               # pointed: two arcs
                        sv = sv ** 0.8
                    pts.append(((ha + hb) / 2 - r * cu, sp + rise * sv))
                for (ua, vva), (ub, vvb) in zip(pts[:-1], pts[1:]):
                    self.m.quad(mat, [P(ua, vva, w), P(ub, vvb, w), P(ub, vb, w), P(ua, vb, w)], self.n, [(ua, -vva), (ub, -vvb), (ub, -vb), (ua, -vb)], col, a, s)
                    nn = -(self.up * (vva + vvb - 2 * sp + .2) + self.d * ((ua + ub) - (ha + hb)))
                    nn = nn / (np.linalg.norm(nn) + 1e-9)
                    self.m.quad(mat, [P(ua, vva, w - D), P(ub, vvb, w - D), P(ub, vvb, w), P(ua, vva, w)], nn, [(0, 0), (.2, 0), (.2, D), (0, D)], col, a * .6, s)
            x = hb
        self.rect(mat, x, u1, v0, v1, w, col, a)

    def rod(self, mat, p0, p1, r, col, a=1.0, k=4):
        """thin prism between two (u, v, w) points"""
        tube(self.m, mat, self.P(*p0), self.P(*p1), r, r, col, a, self.seed, k)


def tube(m, mat, A, B, r0, r1, col, a=1.0, seed=0.0, k=6, cap=False):
    ax = B - A
    L = np.linalg.norm(ax)
    if L < 1e-6:
        return
    ax = ax / L
    t = np.cross(ax, [0, 1, 0]) if abs(ax[1]) < .9 else np.cross(ax, [1, 0, 0])
    t = t / np.linalg.norm(t)
    b = np.cross(ax, t)
    for i in range(k):
        c0, c1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        d0, d1 = t * math.cos(c0) + b * math.sin(c0), t * math.cos(c1) + b * math.sin(c1)
        n = d0 + d1
        m.quad(mat, [A + d0 * r0, A + d1 * r0, B + d1 * r1, B + d0 * r1], n / np.linalg.norm(n),
               [(c0 * r0, 0), (c1 * r0, 0), (c1 * r0, -L), (c0 * r0, -L)], col, a, seed)
        if cap:
            m.tri(mat, [B, B + d0 * r1, B + d1 * r1], ax, [(0, 0), (r1, 0), (0, r1)], col, a, seed)


def catenary(m, A, B, sag, r, rng, k=9, mat="wire", col=(.018, .018, .02)):
    pts = [A + (B - A) * t - np.array([0, sag * 4 * t * (1 - t), 0]) for t in np.linspace(0, 1, k + 1)]
    for p, q in zip(pts[:-1], pts[1:]):
        tube(m, mat, p, q, r, r, col, 1, 0, 3)


GRIME, PATCH, POSTER = range(0, 13), range(13, 23), range(23, 41)
RUNS = (0, 4, 7, 10, 11)                                         # drips that hang from an edge


def decal(f, rng, k, u, v, w, h, off=.012, a=1.0):
    """thin picture on the wall: centre u, bottom v, size w x h"""
    x, y, e = k % 8 / 8, k // 8 / 8, 6 / 2048
    q = [(x + e, y + .125 - e), (x + .125 - e, y + .125 - e), (x + .125 - e, y + e), (x + e, y + e)]
    if rng.random() < .5:
        q = [q[1], q[0], q[3], q[2]]
    off += rng.uniform(0, .006)
    f.m.quad("decal", [f.P(u - w / 2, v, off), f.P(u + w / 2, v, off), f.P(u + w / 2, v + h, off), f.P(u - w / 2, v + h, off)], f.n, q, (1, 1, 1), a, f.seed)


# ------------------------------------------------------------------ openings
ROOM_P = .3            # share of upper-floor windows left open onto a furnished room (0 switches rooms off)
WALLS = [lin(*c) for c in ((168, 214, 190), (150, 196, 222), (232, 196, 196), (236, 226, 190), (226, 232, 176), (206, 206, 214), (240, 236, 226))]


def room(f, rr, ua, ub, fl, ce, D, cw, curtain):
    """Furnished room behind an open window: walls, tiled floor, ceiling, tube light, fan, almirah, sofa / bed, calendar.
    ua..ub across the wall, fl..ce floor to ceiling, back wall at w = -.24 - D. All faces look inward (one-sided)."""
    w0, wb = -.24, -.24 - D
    P, m, s, d, n, up = f.P, f.m, f.seed, f.d, f.n, f.up
    wall = rr.choice(WALLS)
    q = lambda mat, pts, nn, col, a=.85: m.quad(mat, pts, nn, [(0, 0), (1, 0), (1, 1), (0, 1)], col, a, s)
    f.rect("paint", ua, ub, fl, ce, wb, wall, .9)                                                     # back wall
    for u, nn in ((ua, d), (ub, -d)):                                                                 # side walls
        q("paint", [P(u, fl, w0), P(u, fl, wb), P(u, ce, wb), P(u, ce, w0)], nn, tuple(c * .9 for c in wall), .9)
    fc = rr.choice((lin(196, 190, 178), lin(170, 168, 160), lin(150, 120, 96), lin(206, 200, 188)))
    m.quad("slabs", [P(ua, fl, w0), P(ub, fl, w0), P(ub, fl, wb), P(ua, fl, wb)], up, [(ua, w0), (ub, w0), (ub, wb), (ua, wb)], fc, .4, s)
    q("plaster", [P(ua, ce, w0), P(ub, ce, w0), P(ub, ce, wb), P(ua, ce, wb)], -up, lin(236, 234, 228), .9)
    cu, W = (ua + ub) / 2, ub - ua
    t = rr.uniform(-.25, .25) * W
    f.box("metal", cu + t - .65, cu + t + .65, ce - .42, ce - .36, wb, wb + .05, lin(230, 230, 230), .6)   # tube fitting
    f.box("tubelight", cu + t - .6, cu + t + .6, ce - .41, ce - .375, wb + .05, wb + .07, (1, 1, 1), 1)
    if rr.random() < .75:                                                                             # ceiling fan
        wf = (w0 + wb) / 2
        f.box("metal", cu - .015, cu + .015, ce - .32, ce, wf - .015, wf + .015, lin(90, 90, 90), .6)
        f.box("metal", cu - .09, cu + .09, ce - .4, ce - .32, wf - .09, wf + .09, lin(120, 92, 60), .5)
        a0 = rr.uniform(0, 2.1)
        for k in range(3):
            a = a0 + k * 2.094
            c_, s_ = math.cos(a), math.sin(a)
            pt = lambda r, o: P(cu + c_ * r - s_ * o, ce - .37, wf + s_ * r + c_ * o)
            q("metal", [pt(.08, -.06), pt(.62, -.07), pt(.62, .07), pt(.08, .06)], -up, lin(130, 104, 74), .5)
            q("metal", [pt(.08, -.06), pt(.08, .06), pt(.62, .07), pt(.62, -.07)], up, lin(130, 104, 74), .5)
    side = rr.choice((-1, 1))
    if W > 1.9 and rr.random() < .8:                                                                  # steel almirah
        aw = rr.uniform(.8, 1.0)
        a = ua + .08 if side < 0 else ub - .08 - aw
        f.box("metal", a, a + aw, fl, fl + rr.uniform(1.75, 1.95), wb, wb + .55, rr.choice((lin(150, 160, 150), lin(120, 130, 150), lin(170, 150, 120))), .5)
    if rr.random() < .7:                                                                              # sofa / charpai / bed
        bw_ = min(W * .55, rr.uniform(1.2, 1.8))
        a = ub - .1 - bw_ if side < 0 else ua + .1
        col = rr.choice(CLOTH)
        f.box("fabric", a, a + bw_, fl, fl + .42, wb + .05, wb + .85, col, .9)
        f.box("fabric", a, a + bw_, fl + .42, fl + .85, wb + .05, wb + .22, tuple(c * .85 for c in col), .9)
    if rr.random() < .6:                                                                              # calendar / picture
        cu2 = cu + rr.uniform(-.3, .3) * W
        f.box("paint", cu2 - .2, cu2 + .2, fl + 1.5, fl + 2.0, wb, wb + .02, rr.choice((lin(220, 60, 50), lin(40, 110, 70), lin(240, 220, 200))), .7)
    if curtain:                                                                                       # curtain pulled to one side
        f.rect("fabric", cw[0] if side > 0 else (cw[0] + cw[1]) / 2 + .1, (cw[0] + cw[1]) / 2 - .1 if side > 0 else cw[1], cw[2], cw[3], -.3, curtain, .6)


def window(f, rng, st, u0, u1, v0, v1, arch, room_at=None):
    m, w = st["win"] if isinstance(st["win"], str) else rng.choice(st["win"]), -0.2
    wc = st["frame"]
    dark = (.02, .024, .028)
    curtain = rng.random() < .3
    cc = rng.choice(CLOTH) if curtain else dark
    if room_at is None:
        f.rect("fabric" if curtain else "glass", u0, u1, v0, v1, w, cc, .6)
    else:                                                    # open window onto a room (own random stream: the street stays the same)
        ua, ub, fl, ce, rr = room_at
        room(f, rr, ua, ub, fl, ce, rr.uniform(2.3, 3.1), (u0, u1, v0, v1), cc if curtain else None)
    fr = .07
    for a, b in ((u0, u0 + fr), (u1 - fr, u1), ((u0 + u1) / 2 - fr / 2, (u0 + u1) / 2 + fr / 2)):
        f.box("wood", a, b, v0, v1, w, w + .07, wc, .85)
    for v in (v0, v1 - fr if not arch else v1 - (u1 - u0) / 2, (v0 + v1) / 2 + .2):
        f.box("wood", u0, u1, v, v + fr, w, w + .065, wc, .85)
    if m == "shutter":
        hw = (u1 - u0) / 2
        top = v1 - (hw if arch else 0)
        for k, (a, b) in enumerate(((u0, u0 + hw), (u0 + hw, u1))):
            s = rng.random()
            if room_at is not None and s < .45:                  # rooms keep their shutters open
                s = .5 + s * .6
            if s < .45:                                          # closed leaf with louvres
                f.box("wood", a + .02, b - .02, v0, top, w + .06, w + .11, wc, .8)
                lc = tuple(min(1, .55 + c * 1.6) for c in wc)
                f.rect("louvre", a + .02, b - .02, v0, top, w + .113, lc, .9, [(0, -v0), (1, -v0), (1, -top), (0, -top)])
            elif s < .8:                                         # open, swung out
                uu = u0 - .02 if k == 0 else u1 + .02
                f.box("wood", uu - .025, uu + .025, v0, top, 0.0, hw * .95, wc, .8, back=True)
                lc = tuple(min(1, .55 + c * 1.6) for c in wc)
                for sg in (-1, 1):
                    q = [f.P(uu + .028 * sg, v0, .02), f.P(uu + .028 * sg, v0, hw * .93), f.P(uu + .028 * sg, top, hw * .93), f.P(uu + .028 * sg, top, .02)]
                    f.m.quad("louvre", q, f.d * sg, [(0, -v0), (1, -v0), (1, -top), (0, -top)], lc, .9, f.seed)
    elif m == "grille":
        n = max(3, int((u1 - u0) / .14))
        for i in range(n + 1):
            u = u0 + (u1 - u0) * i / n
            f.box("metal", u - .011, u + .011, v0, v1, -.03, -.008, (.05, .05, .05), .6, top=False, bottom=False)
        for v in np.linspace(v0 + .1, v1 - .1, 4):
            f.box("metal", u0, u1, v - .012, v + .012, -.035, -.012, (.05, .05, .05), .6)
    if rng.random() < st.get("chajja", 0):
        f.box("concrete", u0 - .25, u1 + .25, v1 + .12, v1 + .22, 0, .62, st["trim"], .6)
    if not arch and rng.random() < .5:
        f.box(st["mat"], u0 - .12, u1 + .12, v0 - .12, v0, 0, .14, st["trim"], .7)
    if st.get("surround"):
        for a, b in ((u0 - .16, u0), (u1, u1 + .16)):
            f.box(st["mat"], a, b, v0 - .1, v1 + .05 - (0 if not arch else (u1 - u0) / 2), 0, .07, st["trim"], .9)
        if not arch:
            f.box(st["mat"], u0 - .24, u1 + .24, v1, v1 + .2, 0, .12, st["trim"], .85)
        else:
            c, r, sp = (u0 + u1) / 2, (u1 - u0) / 2, v1 - (u1 - u0) / 2
            for k in range(10):
                t0, t1 = math.pi * k / 10, math.pi * (k + 1) / 10
                q = lambda t, rr: f.P(c - rr * math.cos(t), sp + rr * math.sin(t), .07)
                f.m.quad(st["mat"], [q(t0, r), q(t1, r), q(t1, r + .18), q(t0, r + .18)], f.n, [(t0, 0), (t1, 0), (t1, .2), (t0, .2)], st["trim"], .9, f.seed)


CLOTH = [lin(*c) for c in ((146, 72, 64), (74, 94, 122), (200, 186, 160), (116, 88, 104), (84, 110, 98), (176, 146, 92), (216, 212, 204), (92, 70, 60), (190, 184, 176), (130, 120, 112))]
AWN = [lin(*c) for c in ((130, 44, 38), (36, 74, 92), (60, 92, 60), (150, 120, 70), (96, 92, 88), (178, 160, 130))]


def laundry(f, rng, u0, u1, v, w):
    u = u0 + .1
    while u < u1 - .4:
        wd, h = rng.uniform(.4, .9), rng.uniform(.5, 1.1)
        if u + wd > u1:
            break
        col, K = rng.choice(CLOTH), 6
        for k in range(K):
            a, b = u + wd * k / K, u + wd * (k + 1) / K
            wa, wb = w + .05 * math.sin(k * 1.9 + u), w + .05 * math.sin((k + 1) * 1.9 + u)
            f.m.quad("fabric", [f.P(a, v - h, wa * 1 + .02), f.P(b, v - h, wb + .02), f.P(b, v, w), f.P(a, v, w)], f.n, [(a, 0), (b, 0), (b, -h), (a, -h)], col, .85, f.seed)
        u += wd + rng.uniform(.05, .7)


def ac_unit(f, rng, u, v, w=0.0):
    c = lin(*rng.choice(((214, 208, 192), (196, 190, 178), (176, 172, 160))))
    f.box("metal", u - .42, u + .42, v, v + .56, w + .08, w + .4, c, .55, back=True)
    for k in range(8):                                           # fan grille ring
        t0, t1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
        q = lambda t, r: f.P(u - .1 + r * math.cos(t), v + .28 + r * math.sin(t), w + .404)
        f.m.quad("metal", [q(t0, .02), q(t1, .02), q(t1, .21), q(t0, .21)], f.n, [(0, 0), (.1, 0), (.1, .1), (0, .1)], (.03, .03, .03), .4, f.seed)
    for du in (-.36, .34):
        f.box("metal", u + du, u + du + .03, v - .05, v, w, w + .42, (.06, .05, .05), .5)
    f.rod("metal", (u + .3, v, w + .1), (u + .34, max(v - 2.4, .4), w + .03), .012, (.5, .5, .48), .6)


def balcony(f, rng, st, kind, u0, u1, v, d, ceil):
    tc = st["trim"]
    f.box("concrete", u0, u1, v - .16, v, 0, d, tc, .6)
    n = max(2, int((u1 - u0) / 1.6) + 1)
    for i in range(n):                                           # brackets
        u = u0 + .12 + (u1 - u0 - .3) * i / (n - 1)
        P = f.P
        for du in (0, .1):
            f.m.tri("concrete", [P(u + du, v - .16, 0), P(u + du, v - .16, d * .8), P(u + du, v - .62, 0)], f.d * (-1 if du == 0 else 1), [(0, 0), (d, 0), (0, .5)], tc, .6, f.seed)
        f.m.quad("concrete", [P(u, v - .16, d * .8), P(u + .1, v - .16, d * .8), P(u + .1, v - .62, 0), P(u, v - .62, 0)], f.n * .6 - f.up * .8, [(0, 0), (.1, 0), (.1, .7), (0, .7)], tc, .5, f.seed)
    ret = [(None, d)]
    iron = st.get("iron", (.05, .05, .055))

    def sides(fn):
        fn()
        for u in (u0, u1):
            s = Frame.__new__(Frame)
            s.m, s.a, s.L, s.seed = f.m, f.P(u, 0, 0), d, f.seed
            s.d, s.n, s.up = f.n, f.d * (-1 if u == u0 else 1), f.up
            yield s

    def rail(fr, L, w, kind):
        if kind == "iron":
            for vv in (.08, .5, .98):
                fr.box("metal", 0, L, v + vv, v + vv + .035, w - .035, w, iron, .8)
            k = max(2, int(L / .13))
            for i in range(k + 1):
                u = (L - .02) * i / k
                fr.box("metal", u, u + .018, v, v + 1.0, w - .028, w - .01, iron, .8, top=False, bottom=False, back=True)
        elif kind == "parapet":
            fr.box(st["mat"], 0, L, v, v + .92, w - .1, w, st["wall2"], .8, back=True)
            fr.box("concrete", -.03, L + .03, v + .92, v + .99, w - .13, w + .03, tc, .7, back=True)
            k = max(1, int(L / 1.1))
            for i in range(k):
                a = L * i / k + .14
                fr.box(st["mat"], a, L * (i + 1) / k - .14, v + .2, v + .74, w, w + .03, tc, .85)
        elif kind == "bamboo":
            fr.box("wood", 0, L, v + .95, v + 1.02, w - .05, w + .01, lin(150, 116, 70), .8)
            f_h = .97
            fr.box("bamboo", 0, L, v - .06, v + f_h, w - .03, w, (1, 1, 1), .85, back=True)
            k = int(L / .16)
            for i in range(k):                                   # a few loose sticks break the straight top edge
                u = L * (i + rng.random()) / k
                fr.box("bamboo", u, u + .03, v + f_h - .02, v + f_h + rng.uniform(.01, .07), w - .025, w - .005, (1, 1, 1), .8, back=True, bottom=False)
        elif kind == "cage":
            fr.box(st["mat"], 0, L, v, v + .5, w - .08, w, st["wall2"], .75, back=True)
            k = max(2, int(L / .15))
            for i in range(k + 1):
                u = (L - .02) * i / k
                fr.box("metal", u, u + .018, v + .5, ceil, w - .03, w - .012, iron, .7, top=False, bottom=False, back=True)
            for vv in np.arange(v + .9, ceil, .55):
                fr.box("metal", 0, L, vv, vv + .022, w - .034, w - .006, iron, .7)
        elif kind == "jali":
            fr.box("concrete", 0, L, v + .9, v + 1.0, w - .12, w + .02, tc, .7, back=True)
            k = max(1, int(L / .27))
            for i in range(k + 1):
                u = L * i / k
                fr.box("concrete", max(u - .03, 0), min(u + .03, L), v, v + .9, w - .1, w, st["wall2"], .75, back=True, top=False, bottom=False)
            for vv in (0, .28, .56):
                fr.box("concrete", 0, L, v + vv, v + vv + .055, w - .1, w, st["wall2"], .7, back=True)

    fo = Frame.__new__(Frame)
    fo.m, fo.a, fo.L, fo.seed, fo.d, fo.n, fo.up = f.m, f.P(u0, 0, 0), u1 - u0, f.seed, f.d, f.n, f.up
    for s in sides(lambda: rail(fo, u1 - u0, d, kind)):
        rail(s, d, 0.0, kind)
    if rng.random() < .5:
        laundry(f, rng, u0, u1, v + (1.04 if kind != "cage" else 1.9), d + .03 if kind != "cage" else d * .6)
    if rng.random() < .3:
        ac_unit(f, rng, rng.uniform(u0 + .5, max(u1 - .5, u0 + .55)), v + 1.75 if kind == "cage" else v + .02, d - .02 if kind == "cage" else .1)
    for _ in range(rng.randint(0, 2)):                           # buckets / pots
        a = f.P(rng.uniform(u0 + .2, u1 - .2), v, d * rng.uniform(.3, .75))
        tube(f.m, "metal", a, a + np.array([0, rng.uniform(.25, .4), 0]), .11, .15, rng.choice(CLOTH), .7, f.seed, 8, True)
    if kind in ("iron", "bamboo") and rng.random() < .3:         # roller blind
        h = rng.uniform(.6, 1.3)
        f.rect("bamboo", u0 + .05, u1 - .05, ceil - h, ceil, d * .92, (1, 1, 1), .75)


# ------------------------------------------------------------------ shops
def sign_uv(k):
    c, r = k % 4, k // 4
    e = .002
    return [(c / 4 + e, (r + 1) / 16 - e), ((c + 1) / 4 - e, (r + 1) / 16 - e), ((c + 1) / 4 - e, r / 16 + e), (c / 4 + e, r / 16 + e)]


# what each signboard sells (row by row in signs.jpg): 0 grocery 1 cloth 2 pharmacy 3 books 4 electronics 5 hardware 6 food 7 shoes / watches
# 8 = thread spools (tailors), 9 = bottles
SELLS = [8, 4, 4, 2, 6, 0, 1, 5, 4, 6, 6, 7, 7, 7, 3, 5, 6, 3, 7, 0, 1, 6, 0, 5, 6, 6, 8, 2, 4, 1, 1, 6, 6, 6, 8, 4, 0, 1, 6, 5, 6, 0, 3, 0, 6, 6, 6, 8]


def goods_uv(cat, fr, off=0.0):
    e = .004
    u0, u1 = cat % 4 / 4 + e, (cat % 4 + 1) / 4 - e
    v0, v1 = cat // 4 / 4 + e, (cat // 4 + 1) / 4 - e
    fr = min(fr, 1)
    a = u0 + (u1 - u0) * (1 - fr) * off
    return [(a, v1), (a + (u1 - u0) * fr, v1), (a + (u1 - u0) * fr, v0), (a, v0)]


def shop(f, rng, st, u0, u1, H, deck, signs):
    """One shop unit between u0 and u1; H = height of the opening; deck = pavement height."""
    w, P, up = u1 - u0, f.P, f.up
    cat, r2 = SELLS[signs[-1] % 48] if signs else 0, random.Random(int(u0 * 977 + f.seed * 1e6))
    state = rng.choices(("open", "closed", "half"), (.5, .34, .16))[0]
    step = rng.choice((.06, .16, .3))                        # never 0: a step level with the pavement flickers
    f.box("concrete", u0, u1, 0, deck + step, -.3, rng.choice((.06, .35)), lin(140, 134, 124), .4)
    sc = lin(*rng.choice(((120, 128, 132), (74, 98, 116), (64, 96, 80), (132, 112, 84), (110, 60, 52), (150, 148, 142))))
    v0 = deck + step
    if state != "open":
        vb = v0 if state == "closed" else v0 + (H - v0) * rng.uniform(.35, .7)
        if r2.random() < .24:
            uu = r2.uniform(0, 1.6)
            f.rect("shutterp", u0, u1, vb, H, -.22, (1, 1, 1), .85, [(uu, -vb), (uu + w, -vb), (uu + w, -H), (uu, -H)])
        else:
            f.rect("shutter", u0, u1, vb, H, -.22, tuple(min(1, c * 1.9) for c in sc), rng.uniform(.5, .95))
        f.box("metal", u0, u1, vb - .02, vb + .07, -.26, -.17, (.06, .06, .06), .5)
    if state != "closed":
        D = rng.uniform(2.6, 3.6)
        wl = lin(*rng.choice(((188, 182, 160), (150, 172, 160), (200, 176, 140), (150, 150, 158))))
        for u, n in ((u0, f.d), (u1, -f.d)):
            f.m.quad("plaster", [P(u, v0, -D), P(u, v0, 0), P(u, H, 0), P(u, H, -D)], n, [(0, 0), (D, 0), (D, -H), (0, -H)], wl, .5, f.seed)
        props, covered, counter = ([], [], False)
        if SHOP_PROPS is not None:                               # real 3D props from the owner's images (shop_props.py)
            import shop_props
            props, covered, counter = shop_props.plan(cat, u0, u1, D, H - v0, int(u0 * 977 + f.seed * 1e6))
            SHOP_PROPS.extend(shop_props.record(f, n, u, w_, v0, s_) for n, u, w_, s_ in props)
        goods.stock(f, r2, cat, u0, u1, v0, H, D, covered)       # real 3D stock
        for vv, n, mt, cc in ((v0, up, "slabs", (1, 1, 1)), (H, -up, "concrete", wl)):
            e0 = -.3 if vv == v0 else 0.0                        # the step block is the floor in front of -0.3: never two floors at one height
            f.m.quad(mt, [P(u0, vv, -D), P(u1, vv, -D), P(u1, vv, e0), P(u0, vv, e0)], n, [(u0, -D), (u1, -D), (u1, e0), (u0, e0)], cc, .5, f.seed)
        f.box("tubelight", u0 + w * .25, u0 + w * .75, H - .1, H - .05, -D * .5 - .03, -D * .5 + .03, (1, 1, 1))
        if rng.random() < .7:                                    # counter (the random draws stay even when a 3D prop replaces it)
            c0 = rng.uniform(u0 + .1, u0 + w * .3)
            ccol = lin(*rng.choice(((150, 96, 60), (70, 110, 120), (190, 180, 160))))
            if not counter:
                f.box("wood", c0, c0 + w * .55, v0, v0 + .95, -.9, -.35, ccol, .6)
            if cat != 6 and not counter:
                f.box("wood", c0 - .03, c0 + w * .55 + .03, v0 + .95, v0 + .99, -.94, -.31, lin(70, 56, 44), .7)
    # fascia box + sign
    fh = .95
    f.box("metal", u0 + .03, u1 - .03, H + .02, H + fh, -.02, .2, lin(*rng.choice(((70, 66, 60), (96, 88, 76), (60, 70, 78)))), .5)
    if rng.random() < .9 and signs:
        sw = min(w - .12, (fh - .1) * 4)
        sh = sw / 4
        c = (u0 + u1) / 2
        vc = H + fh / 2 + .01
        f.rect("signs", c - sw / 2, c + sw / 2, vc - sh / 2, vc + sh / 2, .215, (1, 1, 1), 1, sign_uv(signs.pop()))
    # projecting board
    if rng.random() < .35 and signs:
        u, vv = rng.uniform(u0 + .2, u1 - .2), H + fh + rng.uniform(.1, .8)
        k = sign_uv(signs.pop())
        for s in (-1, 1):
            q = [P(u + .03 * s, vv, .25), P(u + .03 * s, vv, 1.65), P(u + .03 * s, vv + .35, 1.65), P(u + .03 * s, vv + .35, .25)]
            f.m.quad("signs", q, f.d * s, k if s < 0 else [k[1], k[0], k[3], k[2]], (1, 1, 1), 1, f.seed)
        f.rod("metal", (u, vv + .4, 0), (u, vv + .4, 1.65), .02, (.05, .05, .05))
    # awning
    if rng.random() < .55:
        ext, drop, col, K = rng.uniform(.9, 1.7), rng.uniform(.25, .6), rng.choice(AWN), 7
        am = "awning" if r2.random() < .5 else "fabric"
        if am == "awning":
            col = lin(*r2.choice(((255, 255, 255), (236, 246, 255), (220, 255, 230), (255, 236, 220))))
        for k in range(K):
            a, b = u0 + w * k / K, u0 + w * (k + 1) / K
            s0, s1 = .09 * math.sin(k * 2.1 + u0), .09 * math.sin((k + 1) * 2.1 + u0)
            mid = -.06
            A, B = [P(a, H, .2), P(a, H - drop * .5 + mid + s0 * .5, .2 + ext * .5), P(a, H - drop + s0, .2 + ext)], [P(b, H, .2), P(b, H - drop * .5 + mid + s1 * .5, .2 + ext * .5), P(b, H - drop + s1, .2 + ext)]
            for j in range(2):
                f.m.quad(am, [A[j], B[j], B[j + 1], A[j + 1]], f.up * .85 + f.n * .5, [(a, j * ext * .5), (b, j * ext * .5), (b, (j + 1) * ext * .5), (a, (j + 1) * ext * .5)], col, .55, f.seed)
            f.m.quad(am, [A[2], B[2], B[2] - up * .2, A[2] - up * .2], f.n, [(a, 0), (b, 0), (b, .2), (a, .2)], tuple(c * .8 for c in col), .6, f.seed)
        for u in (u0 + .05, u1 - .05):
            f.rod("metal", (u, H - .1, 0), (u, H - drop, .2 + ext), .018, (.06, .06, .06))


# ------------------------------------------------------------------ styles
def style(name, wall, trim, **k):
    d = dict(name=name, mat="plaster", wall=lin(*wall), wall2=lin(*k.pop("wall2", wall)), trim=Trim(lin(*trim)), frame=lin(90, 70, 52), win=["grille", "shutter"],
             arch=0, balc=["iron"], floors=(3, 4), parapet="plain", bay=3.0, pilaster=False, surround=False, chajja=0.0, balc_p=.6)
    d.update(k)
    return d


STYLES = [
    style("rose-deco", (244, 238, 236), (150, 104, 102), mat="wpink", wall2=(250, 246, 244), parapet="stepped", win="grille", balc=["parapet"], chajja=.4, bay=3.4),
    style("teal-deco", (246, 246, 244), (186, 194, 182), mat="wteal", parapet="stepped", balc=["parapet", "iron"], win="grille", bay=3.2, frame=lin(200, 200, 190)),
    style("ochre-bamboo", (214, 200, 188), (150, 108, 76), mat="wochre", balc=["bamboo"], floors=(4, 5), parapet="balustrade", bay=3.1, balc_p=.95, frame=lin(120, 78, 50)),
    style("gizri-gable", (255, 255, 255), (235, 225, 210), mat="stone", arch=1, win="shutter", balc=["iron"], floors=(2, 3), parapet="gable", bay=2.7, surround=True, balc_p=.25, frame=lin(70, 92, 84)),
    style("gizri-arcade", (245, 240, 230), (225, 215, 200), mat="stone", arch=2, win="shutter", balc=["iron"], floors=(2, 3), parapet="balustrade", bay=2.8, surround=True, pilaster=True, balc_p=.45, frame=lin(84, 60, 44)),
    style("cream-iron", (248, 240, 226), (190, 170, 138), mat="wcream", balc=["iron"], floors=(3, 4), parapet="balustrade", surround=True, pilaster=True, win="shutter", frame=lin(60, 96, 92), balc_p=.7),
    style("raw-sixties", (255, 250, 244), (140, 136, 128), mat="wconc", balc=["cage", "jali"], win="grille", chajja=.8, floors=(4, 5), balc_p=.8, bay=3.4),
    style("faded-blue", (128, 148, 164), (196, 196, 188), mat="plasterold", balc=["iron", "cage"], win=["grille", "shutter"], chajja=.5, frame=lin(170, 160, 140)),
    style("pale-jali", (240, 228, 184), (176, 160, 120), mat="wcream", balc=["jali", "parapet"], win="grille", chajja=.6, floors=(3, 5), bay=3.3),
    style("terracotta", (174, 116, 88), (196, 170, 136), balc=["parapet", "cage"], win="grille", chajja=.5, floors=(3, 4), parapet="stepped"),
    style("mint", (140, 170, 146), (206, 202, 182), mat="plasterold", balc=["iron", "jali"], win="shutter", surround=True, frame=lin(120, 60, 50)),
    style("whitewash", (255, 253, 250), (176, 168, 156), mat="wcream", balc=["iron", "bamboo"], win=["shutter", "grille"], chajja=.3, floors=(2, 4)),
    style("mustard", (248, 240, 226), (168, 122, 66), mat="wochre", balc=["cage", "parapet"], win="grille", floors=(4, 5), bay=3.2, balc_p=.9, chajja=.3),
]
G_H, F_H = 4.35, 3.25


def facade(f, rng, st, floors, deck, signs, detail=True):
    """Street front on frame f. Returns the roof height."""
    L, top = f.L, G_H + floors * F_H
    n = max(1, round(L / st["bay"]))
    bw = L / n
    mat, wall, trim = st["mat"], st["wall"], st["trim"]
    # ---- ground floor
    if detail:
        ns = max(1, round(L / 3.5))
        sw = L / ns
        H = 3.2
        pw = .24
        for i in range(ns + 1):
            u = i * sw
            f.box(mat, max(u - pw, 0), min(u + pw, L), 0, H, -.28, .04, trim if i % 2 else wall, .45)
        entry = rng.randrange(ns) if ns > 2 and rng.random() < .8 else -1
        for i in range(ns):
            a, b = i * sw + (pw if i else pw), (i + 1) * sw - pw
            if i == entry:                                       # stair entrance to the flats
                f.box("concrete", a, b, 0, deck + .15, -1.6, 0, lin(120, 112, 100), .3)
                f.rect("wood", a, b, deck, H, -1.6, lin(60, 48, 40), .4)
                for u, nn in ((a, f.d), (b, -f.d)):
                    f.m.quad("plasterold", [f.P(u, 0, -1.6), f.P(u, 0, 0), f.P(u, H, 0), f.P(u, H, -1.6)], nn, [(0, 0), (1.6, 0), (1.6, -H), (0, -H)], wall, .3, f.seed)
                f.m.quad("concrete", [f.P(a, H, -1.6), f.P(b, H, -1.6), f.P(b, H, 0), f.P(a, H, 0)], -f.up, [(0, 0), (1, 0), (1, 1), (0, 1)], wall, .3, f.seed)
                for k in range(int((b - a) / .2)):               # folding iron gate
                    u = a + .1 + k * .2
                    f.box("metal", u, u + .025, deck, H - .4, -.2, -.17, (.06, .07, .08), .6, top=False, bottom=False)
                for k in range(rng.randint(3, 8)):               # meter boxes
                    f.box("metal", b + .02 - .5 + (k % 4) * .12 - .02, b - .38 + (k % 4) * .12, 1.5 + (k // 4) * .34, 1.78 + (k // 4) * .34, -.2, -.02, lin(120, 124, 120), .5)
                f.rect(mat, a, b, H, G_H, 0, wall, .6)
            else:
                shop(f, rng, st, a, b, H, deck, signs)
        f.rect(mat, 0, L, H, G_H, -.03, wall, .6)
    else:
        f.rect(mat, 0, L, 0, G_H, 0, wall, .4)
    # ---- string course + upper floors
    f.box(mat, 0, L, G_H - .14, G_H + .06, 0, .16, trim, .7)
    rd = random.Random(int(f.seed * 1e6) + 5)
    if detail:
        for _ in range(int(L / 1.6)):                            # grime hanging from the string course, patches, rust
            t = rd.random()
            u_, fl_ = rd.uniform(.5, L - .5), rd.randrange(floors)
            if t < .55:
                ww = rd.uniform(.5, 1.1)
                decal(f, rd, rd.choice(RUNS + (1, 8)), u_, G_H + (fl_ + 1) * F_H - .12 - ww, ww, ww, .011)
            elif t < .8:
                ww = rd.uniform(.4, .9)
                decal(f, rd, rd.choice((2, 3, 5, 9)), u_, G_H + fl_ * F_H + .1, ww, ww, .011)
        ns_ = max(1, round(L / 3.5))
        for i in range(ns_ + 1):                                 # posters and bills on the shop pillars
            u_ = min(max(i * L / ns_, .2), L - .2)
            for _ in range(rd.choice((0, 1, 1, 2, 3))):
                ww = rd.uniform(.24, .4)
                decal(f, rd, rd.choice(POSTER) if rd.random() < .75 else rd.choice(PATCH), u_ + rd.uniform(-.05, .05), rd.uniform(.9, 2.3), ww, ww * 1.3, .05)
    bal_bays = [rng.random() < st["balc_p"] for _ in range(n)]
    if rng.random() < .3:
        bal_bays = [True] * n
    kind = rng.choice(st["balc"])
    for fl in range(floors):
        v0, v1 = G_H + fl * F_H, G_H + (fl + 1) * F_H
        holes, act = [], []
        for i in range(n):
            c = (i + .5) * bw
            bal = detail and bal_bays[i]
            hw = min(.95 if bal else .62, bw / 2 - .4)
            if hw < .25:
                continue
            h0, h1 = (v0 + .06, v0 + 2.45) if bal else (v0 + .95, v0 + 2.5)
            ar = st["arch"] if not (bal and st["arch"] == 2) else 1
            if rng.random() < .06 and not bal:                   # bricked up
                f.box("concrete", c - hw, c + hw, h0, h1, -.02, .02, lin(134, 126, 114), .5)
                continue
            holes.append((c - hw, c + hw, h0, h1, ar))
            act.append((i, c, hw, h0, h1, ar, bal))
        f.wall(mat, 0, L, v0, v1, holes, wall)
        for i, c, hw, h0, h1, ar, bal in act:
            rr = random.Random(int(f.seed * 1e6) * 7919 + fl * 131 + i)
            ra = None
            if detail and ROOM_P and rr.random() < ROOM_P:
                ra = (max(c - bw / 2 + .06, 0.06, c - hw - 1.1), min(c + bw / 2 - .06, L - .06, c + hw + 1.1), v0 + .03, v1 - .12, rr)
            window(f, rng, st, c - hw, c + hw, h0, h1, ar, ra)
            if detail and not bal and rd.random() < .5:              # rain streaks below the sill
                ww = hw * 2 * rd.uniform(.7, 1.1)
                decal(f, rd, rd.choice(RUNS), c, h0 - .12 - ww * .8, ww, ww * .8)
            if detail and not bal and rng.random() < .28:
                ac_unit(f, rng, c + rng.choice((-1, 1)) * .1, h0 - .75)
        if detail:
            i = 0
            while i < n:
                if bal_bays[i]:
                    j = i
                    while j + 1 < n and bal_bays[j + 1] and (kind in ("bamboo",) and (j - i) < 1 or kind in ("parapet", "cage") and (j - i) < 2):
                        j += 1
                    balcony(f, rng, st, kind if rng.random() < .85 else rng.choice(("iron", "cage", "parapet", "jali")), i * bw + .18, (j + 1) * bw - .18, v0, rng.choice((.85, 1.0, 1.15)), v1 - .1)
                    i = j + 1
                else:
                    i += 1
        f.box(mat, 0, L, v1 - .1, v1 + .03, 0, .09, trim, .75)
    if st["pilaster"] and detail:
        for i in range(n + 1):
            u = min(max(i * bw, .14), L - .14)
            f.box(mat, u - .14, u + .14, G_H, top, 0, .1, trim, .9)
    # ---- cornice + parapet
    f.box(mat, -.05, L + .05, top - .05, top + .16, 0, .34, trim, .65)
    f.box(mat, -.03, L + .03, top - .2, top - .05, 0, .18, trim, .7)
    pt = st["parapet"] if detail else "plain"
    if pt == "balustrade":
        f.box(mat, 0, L, top + .16, top + .3, -.22, .05, trim, .8, back=True)
        f.box(mat, 0, L, top + .85, top + 1.0, -.22, .07, trim, .8, back=True)
        k = int(L / .3)
        for i in range(k):
            a = f.P((i + .5) * L / k, top + .3, -.08)
            tube(f.m, mat, a, a + f.up * .28, .05, .1, trim, .8, f.seed, 6)
            tube(f.m, mat, a + f.up * .28, a + f.up * .56, .1, .05, trim, .8, f.seed, 6)
        for i in range(n + 1):
            u = min(max(i * bw, .16), L - .16)
            f.box(mat, u - .16, u + .16, top + .16, top + 1.12, -.26, .09, trim, .85, back=True)
    elif pt == "stepped":
        for k, (fr, h) in enumerate(((1, .85), (.6, 1.35), (.32, 1.85))):
            a = L * (1 - fr) / 2
            f.box(mat, a, L - a, top + .1, top + h, -.2, .02 + .03 * k, wall if k % 2 == 0 else trim, .85, back=True)
            f.box(mat, a - .03, L - a + .03, top + h, top + h + .07, -.23, .07 + .03 * k, trim, .8, back=True)
    elif pt == "gable":
        f.box(mat, 0, L, top + .1, top + .75, -.2, 0, wall, .85, back=True)
        k = max(1, round(L / 6))
        for i in range(k):
            a, b = L * i / k + .1, L * (i + 1) / k - .1
            c, h = (a + b) / 2, min(1.7, (b - a) * .28)
            P = f.P
            for w, nn in ((.02, f.n), (-.22, -f.n)):
                f.m.tri(mat, [P(a, top + .75, w), P(b, top + .75, w), P(c, top + .75 + h, w)], nn, [(a, 0), (b, 0), (c, -h)], wall, .9, f.seed)
            for x, y in ((a, c), (c, b)):
                za, zb = (top + .75, top + .75 + h) if x == a else (top + .75 + h, top + .75)
                nn = f.up + f.d * (-.4 if x == a else .4)
                f.m.quad(mat, [P(x, za + .1, -.28), P(y, zb + .1, -.28), P(y, zb + .1, .12), P(x, za + .1, .12)], nn / np.linalg.norm(nn), [(0, 0), (2, 0), (2, .4), (0, .4)], trim, .8, f.seed)
                f.m.quad(mat, [P(x, za - .05, .12), P(y, zb - .05, .12), P(y, zb + .1, .12), P(x, za + .1, .12)], f.n, [(0, 0), (2, 0), (2, .15), (0, .15)], trim, .8, f.seed)
            tube(f.m, mat, P(c, top + .75 + h, -.1), P(c, top + 1.3 + h, -.1), .1, .03, trim, .9, f.seed, 6)
    else:
        f.box(mat, 0, L, top + .1, top + .95, -.2, 0, wall, .8, back=True)
        f.box("concrete", -.02, L + .02, top + .95, top + 1.03, -.23, .04, trim, .7, back=True)
    # ---- pipes, facade cables
    if detail:
        for _ in range(rng.randint(1, 3)):
            u = rng.choice([rng.randrange(n + 1) * bw]) + rng.uniform(-.15, .15)
            u = min(max(u, .12), L - .12)
            f.rod("metal", (u, deck, .07), (u, top, .07), .05, lin(*rng.choice(((150, 150, 144), (110, 84, 64), (90, 92, 92)))), .5, 6)
            for fl in range(floors):
                f.rod("metal", (u, G_H + fl * F_H + .3, .07), (u + rng.choice((-1, 1)) * .7, G_H + fl * F_H + .5, .04), .03, lin(140, 140, 134), .5)
        for k in range(rng.randint(3, 7)):                       # sagging cables along the fascia line
            v = G_H + rng.uniform(-.25, .55)
            k2 = rng.randint(2, 4)
            for j in range(k2):
                a, b = L * j / k2, L * (j + 1) / k2
                catenary(f.m, f.P(a, v + rng.uniform(-.1, .1), .22 + rng.uniform(0, .12)), f.P(b, v + rng.uniform(-.1, .1), .22 + rng.uniform(0, .12)), rng.uniform(.06, .5), rng.uniform(.007, .014), rng, 7)
    return top


SHOP_PROPS = None     # a list switches on real 3D shop props (shop_props.py); kit.shop() appends placements in mesh metres
ROOF_AVOID = None      # optional shapely area (mesh coords) where no roof clutter may stand (e.g. next to a flyover deck)


def roof_clutter(m, rng, poly, top, seed):
    from shapely.geometry import Point
    x0, y0, x1, y1 = poly.bounds

    def spot(r):
        for _ in range(20):
            p = Point(rng.uniform(x0, x1), rng.uniform(y0, y1))
            if poly.buffer(-r).contains(p) and (ROOF_AVOID is None or ROOF_AVOID.distance(p) > r + .5):
                return np.array([p.x, top, p.y])
    up = np.array([0, 1.0, 0])
    for _ in range(rng.randint(1, 3)):
        p = spot(1.1)
        if p is None:
            continue
        r, h = rng.uniform(.5, .75), rng.uniform(1, 1.4)
        c = lin(*rng.choice(((40, 40, 42), (46, 84, 140), (200, 198, 190))))
        for dx in (-.4, .4):
            tube(m, "concrete", p + [dx, 0, 0], p + [dx, .6, 0], .14, .14, lin(130, 124, 114), .5, seed, 4)
        tube(m, "metal", p + up * .6, p + up * (.6 + h * .85), r, r, c, .7, seed, 14)
        tube(m, "metal", p + up * (.6 + h * .85), p + up * (.6 + h), r, r * .4, c, .7, seed, 14, True)
        tube(m, "metal", p + up * .6, p + up * .58, r, r, c, .6, seed, 14, True)                       # closed bottom
        tube(m, "metal", p + up * (.6 + h), p + up * (.6 + h + .09), r * .42, r * .42, c, .7, seed, 14, True)   # screw lid
    if rng.random() < .6:
        p = spot(2)
        if p is not None:                                        # stair room
            f = Frame(m, (p[0] - 1.6, p[2] + 1.4), (p[0] + 1.6, p[2] + 1.4), (0, 1), seed)
            f.box("plasterold", 0, 3.2, top, top + 2.5, -2.8, 0, lin(176, 166, 150), .6, back=True)
            f.box("concrete", -.2, 3.4, top + 2.5, top + 2.65, -3, .2, lin(140, 134, 124), .6, back=True)
            f.rect("wood", 1, 1.9, top, top + 2.0, .02, lin(70, 84, 90), .6)
    for _ in range(rng.randint(0, 2)):                           # antenna
        p = spot(.4)
        if p is not None:
            h = rng.uniform(2, 3.6)
            tube(m, "metal", p, p + up * h, .025, .02, (.2, .2, .2), .7, seed, 4)
            for k in range(5):
                q = p + up * (h - .1 - k * .16)
                tube(m, "metal", q - [.35 - k * .04, 0, 0], q + [.35 - k * .04, 0, 0], .008, .008, (.3, .3, .3), .8, seed, 3)
    if rng.random() < .5:                                        # dish
        p = spot(.8)
        if p is not None:
            tube(m, "metal", p, p + up * .9, .03, .03, (.2, .2, .2), .7, seed, 5)
            q = p + up * .95
            ax = np.array([.55, .55, -.6]); ax /= np.linalg.norm(ax)
            tube(m, "metal", q, q + ax * .16, .08, .62, (.55, .55, .53), .6, seed, 16)
            tube(m, "metal", q + ax * .161, q + ax * .02, .62, .08, (.5, .5, .48), .6, seed, 16)


import goods  # noqa: E402  (uses this module)
