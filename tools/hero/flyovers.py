"""Hero flyovers and bridges for Karachi: real deck sections instead of the map's plain boxes.
Each structure follows its OSM line (build/mapplan/karachi.json, already in compacted world metres) and gets
  - asphalt deck with lane markings, expansion joints at every pier
  - New-Jersey crash barriers (median barrier when both carriageways share the deck), deck fascia
  - precast bulb-tee girders under the slab, hammerhead piers on rubber bearings, painted pier plinths, drain pipes
  - approach ramps walled in reinforced-earth panels (Karachi style), an abutment where the open span starts
  - double-arm lamps on the median (single-arm on the parapets for one-way decks)
  - river / creek bridges: wall piers, concrete balustrade with steel rails, decorative lamps
Mesh space: x = east, y = up, z = south, metres, relative to layout origin.
usage: flyovers.py <group>   (group = clifton | ... see GROUPS)   -> build/hero/flyovers_<group>/"""
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
import billboard_kit as BK  # noqa: E402
from kit import lin  # noqa: E402

CONC = lin(198, 194, 186)
CONC2 = lin(184, 180, 172)          # girders / underside, a touch darker
FASCIA = lin(214, 210, 202)
ROAD = lin(112, 110, 106)
WHITE = lin(236, 236, 230)
YELLOW = lin(232, 186, 48)
BLACK = lin(28, 28, 28)
STEEL = lin(150, 153, 156)
RAIL = lin(222, 224, 220)
RUBBER = lin(30, 30, 30)

CARRIAGE = {"motorway": 11.5, "trunk": 11.0, "primary": 8.0, "secondary": 7.6, "tertiary": 7.0, "trunk_link": 7.0,
            "primary_link": 6.8, "motorway_link": 7.0, "busway": 8.5, "residential": 6.5}
LANES = {"motorway": 3, "trunk": 3, "busway": 2}
STEP = 2.0              # sample spacing along the line (m)
SLOPE = 0.07            # steepest ramp grade (smoothstep ramp: steepest at its middle)
H_WALL = 4.3            # ramps below this height are walled earth fill, above it the deck stands on piers
SPAN = 30.0             # pier spacing
GIRDER_D = 1.65         # slab top to girder bottom


# ---------------------------------------------------------------- line helpers
def resample(pts, step=STEP):
    p = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(p, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    n = max(2, int(s[-1] / step) + 1)
    d = np.linspace(0, s[-1], n)
    return np.stack([np.interp(d, s, p[:, 0]), np.interp(d, s, p[:, 1])], 1), d


def smooth_line(p, k=3):
    """light smoothing so OSM corners become curves (ends fixed)"""
    q = p.copy()
    for _ in range(k):
        q[1:-1] = (q[:-2] + 2 * q[1:-1] + q[2:]) / 4
    return q


def centreline(lines):
    """one carriageway, or the middle of a pair of opposite one-way carriageways (nearest-point average,
    trimmed to where the two run side by side)"""
    from shapely.geometry import LineString, Point
    if len(lines) == 1:
        return np.asarray(lines[0], float), 0.0
    A, B = LineString(lines[0]), LineString(lines[1])
    if A.length < B.length:
        A, B = B, A
    ra, _ = resample(np.asarray(A.coords), 1.0)
    mid, sep = [], []
    for q in ra:
        t = B.project(Point(q))
        if t < .5 or t > B.length - .5:
            continue
        pb = B.interpolate(t)
        mid.append(((q[0] + pb.x) / 2, (q[1] + pb.y) / 2)); sep.append(math.hypot(q[0] - pb.x, q[1] - pb.y))
    return np.asarray(mid), float(np.median(sep))


# ---------------------------------------------------------------- the structure
class Struct:
    def __init__(self, m, pts, origin, hw, kind="flyover", paired=False, level=6.8, seed=0, rails=False, sep=0.0, oneway=False):
        self.m, self.kind, self.hw, self.paired, self.seed, self.rails = m, kind, hw, paired, seed, rails
        self.oneway = oneway or hw.endswith("link")
        p, d = resample(smooth_line(resample(pts, 4.0)[0], 4))
        self.P = p - np.asarray(origin, float)              # (east, south) relative
        self.d, self.L = d, d[-1]
        t = np.gradient(self.P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True)
        self.T = t
        self.S = np.stack([-t[:, 1], t[:, 0]], 1)            # sideways (perpendicular in plan)
        cw = CARRIAGE.get(hw, 7.5)
        self.W = max(2 * cw + 0.8, sep + cw) if paired else (cw + 1.0 if (oneway or hw.endswith("link")) else 2 * cw - 1.0)
        self.e = self.W / 2
        self.level = level
        self.attached = [None, None]                         # deck height where an end joins another deck (slip roads)
        self.keep = {1: np.ones(len(self.P), bool), -1: np.ones(len(self.P), bool)}   # barrier present (gaps where ramps merge)
        self.profile()

    def profile(self):
        """smoothstep ramps from each free end (street level) or attached end (the other deck's height) up to the level"""
        d, L = self.d, self.L
        def rise(x, h0, H):
            R = max(1.5 * (H - h0) / SLOPE, 1.0)
            u = np.clip(x / R, 0, 1)
            return h0 + (H - h0) * u * u * (3 - 2 * u)
        a0, a1 = (v or 0.0 for v in self.attached)
        H = max(self.level, a0, a1)
        need = 1.5 * (H - a0) / SLOPE + 1.5 * (H - a1) / SLOPE + 20
        if L < need:                                        # too short to reach the level: lower the top
            lo, hi = max(a0, a1), H
            for _ in range(30):
                mid = (lo + hi) / 2
                if 1.5 * (mid - a0) / SLOPE + 1.5 * (mid - a1) / SLOPE + 20 > L:
                    hi = mid
                else:
                    lo = mid
            H = lo
        self.H = H
        self.h = np.minimum(np.minimum(rise(d, a0, H), rise(L - d, a1, H)), H)
        self.y = self.h + 0.13                               # road surface

    def height_at(self, q):
        """deck surface height nearest to plan point q (relative coords) and the distance to the centreline"""
        k = int(np.argmin(np.hypot(self.P[:, 0] - q[0], self.P[:, 1] - q[1])))
        return self.h[k], float(np.hypot(*(self.P[k] - q))), k

    def polygon(self, pad=0.0):
        from shapely.geometry import Polygon
        L_ = self.P + self.S * (self.e + pad); R_ = self.P - self.S * (self.e + pad)
        return Polygon(np.concatenate([L_, R_[::-1]])).buffer(0)

    # point on the section: offset o (sideways), height above road surface dy, sample i
    def X(self, i, o, y):
        q = self.P[i] + self.S[i] * o
        return np.array([q[0], y, q[1]])

    def sweep(self, mat, pts, nrm, col, a=1.0, rng=None, absy=False, uvk=1.0):
        """extrude a section polyline pts [(o, dy)] along the samples in rng; nrm[k] = outward (o, y) normal of segment k.
        dy is measured from the road surface unless absy"""
        i0, i1 = rng if rng else (0, len(self.P) - 1)
        if i1 - i0 < 1:
            return
        Y = (lambda i, y: y) if absy else (lambda i, y: self.y[i] + y)
        clen = np.concatenate([[0], np.cumsum([math.hypot(b[0] - a_[0], b[1] - a_[1]) for a_, b in zip(pts[:-1], pts[1:])])])
        for i in range(i0, i1):
            for k in range(len(pts) - 1):
                (oa, ya), (ob, yb) = pts[k], pts[k + 1]
                p = [self.X(i, oa, Y(i, ya)), self.X(i + 1, oa, Y(i + 1, ya)), self.X(i + 1, ob, Y(i + 1, yb)), self.X(i, ob, Y(i, yb))]
                no, ny = nrm[k]
                n = np.array([self.S[i][0] * no, ny, self.S[i][1] * no]); n /= np.linalg.norm(n) + 1e-9
                uv = [(self.d[i] * uvk, clen[k]), (self.d[i + 1] * uvk, clen[k]), (self.d[i + 1] * uvk, clen[k + 1]), (self.d[i] * uvk, clen[k + 1])]
                self.m.quad(mat, p, n, uv, col, a, self.seed)

    def flat(self, mat, o0, o1, dy, col, a=1.0, rng=None, absy=False):
        self.sweep(mat, [(o0, dy), (o1, dy)], [(0, 1)], col, a, rng, absy)

    def runs(self, mask):
        idx = np.flatnonzero(mask)
        if not len(idx):
            return []
        return [(r[0], min(r[-1] + 1, len(self.P) - 1)) for r in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)]

    # ------------------------------------------------------------ deck
    def deck(self):
        e = self.e
        if self.paired:
            for a_, b_ in ((-e + .45, -.42), (.42, e - .45)):
                self.flat("road", a_, b_, 0, ROAD, .8)
            self.jersey(0)
        else:
            self.flat("road", -e + .45, e - .45, 0, ROAD, .8)
        for sgn in (1, -1):
            for rng in self.runs(self.keep[sgn]):
                if self.rails:
                    self.balustrade(sgn, rng)
                else:
                    self.parapet(sgn, rng)
        self.markings()
        for i0, i1 in self.runs(self.h > .7):              # slab edge + underside wherever it stands clear of the ground
            for sgn in (1, -1):
                self.sweep("concrete", [(sgn * e, -.62), (sgn * (e - .35), -.62), (sgn * (e - .35), -.25)], [(0, -1), (-sgn, 0)], CONC2, .55, (i0, i1))
            self.flat_down(-e + .35, e - .35, -.25, (i0, i1))

    def flat_down(self, o0, o1, dy, rng):
        self.sweep("concrete", [(o0, dy), (o1, dy)], [(0, -1)], CONC2, .5, rng)

    def parapet(self, sgn, rng=None):
        """New-Jersey barrier on the edge + deck fascia down to the slab edge"""
        e = self.e
        q = [(e - .45, 0), (e - .45, .08), (e - .27, .33), (e - .2, 1.05), (e, 1.05), (e, -.62)]
        nr = [(-1, .1), (-1, .55), (-1, .1), (0, 1), (1, 0)]
        self.sweep("plaster", [(sgn * o, y) for o, y in q], [(sgn * a_, b_) for a_, b_ in nr], FASCIA, .9, rng)
        self.flat("paint", sgn * (e - .44), sgn * (e - .36), .006, lin(60, 58, 54), .5, rng)     # grime line at the barrier foot

    def balustrade(self, sgn, rng=None):
        """bridge parapet: concrete upstand, cast posts every 2.4 m, two steel rails"""
        e, m = self.e, self.m
        q = [(e - .4, 0), (e - .4, .55), (e, .55), (e, -.62)]
        self.sweep("concrete", [(sgn * o, y) for o, y in q], [(-sgn, 0), (0, 1), (sgn, 0)], FASCIA, .8, rng)
        r0, r1 = rng if rng else (0, len(self.P) - 1)
        for i in range(max(1, r0), r1 + 1):
            if int(self.d[i] / 2.4) == int(self.d[i - 1] / 2.4):
                continue
            c = self.X(i, sgn * (e - .2), self.y[i] + .55)
            K.tube(m, "metal", c, c + np.array([0, .62, 0]), .06, .05, RAIL, .8, self.seed, k=6)
        for yy in (.85, 1.14):
            self.sweep("metal", [(sgn * (e - .27), yy), (sgn * (e - .13), yy), (sgn * (e - .13), yy - .07), (sgn * (e - .27), yy - .07), (sgn * (e - .27), yy)],
                       [(0, 1), (sgn, 0), (0, -1), (-sgn, 0)], RAIL, .85, rng)

    def jersey(self, o):
        q = [(-.4, 0), (-.4, .08), (-.22, .33), (-.12, .95), (.12, .95), (.22, .33), (.4, .08), (.4, 0)]
        nr = [(-1, .1), (-1, .55), (-1, .1), (0, 1), (1, .1), (1, .55), (1, .1)]
        self.sweep("plaster", [(o + a_, y) for a_, y in q], nr, FASCIA, .9)

    def markings(self):
        e = self.e
        lanes = LANES.get(self.hw, 2)
        cars = [(-e + .45, -.42), (.42, e - .45)] if self.paired else [(-e + .45, e - .45)]
        for a_, b_ in cars:
            for edge in (a_ + .35, b_ - .35):                # solid edge lines
                self.flat("paint", edge - .07, edge + .07, .012, WHITE, .8)
            if self.paired or self.oneway:                  # one direction: dashed lane lines only
                nl = lanes if self.paired else max(2, int(round((b_ - a_) / 3.5)))
                for k in range(1, nl):
                    self.dashes(a_ + (b_ - a_) * k / nl)
            else:                                           # two-way deck: yellow double centre line, dashed lanes each side
                for c in (-.13, .13):
                    self.flat("paint", c - .06, c + .06, .012, YELLOW, .8)
                for k in range(1, lanes):
                    self.dashes(a_ / 1 * k / lanes)
                    self.dashes(b_ * k / lanes)

    def dashes(self, o):
        on = (self.d % 9.0) < 3.0
        for i0, i1 in self.runs(on[:-1]):
            self.flat("paint", o - .07, o + .07, .012, WHITE, .75, (i0, i1))

    # ------------------------------------------------------------ under the deck
    def girders(self):
        e = self.e
        ok = self.h - GIRDER_D > .4
        ng = max(3, int(round((self.W - 2.0) / 2.3)) + 1)
        for o in np.linspace(-e + 1.3, e - 1.3, ng):
            q = [(o - .12, -.25), (o - .12, -1.35), (o - .32, -1.45), (o - .32, -GIRDER_D), (o + .32, -GIRDER_D), (o + .32, -1.45), (o + .12, -1.35), (o + .12, -.25)]
            nr = [(-1, 0), (-.4, -1), (-1, 0), (0, -1), (1, 0), (.4, -1), (1, 0)]
            for i0, i1 in self.runs(ok):
                self.sweep("concrete", q, nr, CONC2, .6, (i0, i1))

    def piers(self):
        """hammerhead piers every SPAN m where the deck is clear of the walled ramps"""
        m, e = self.m, self.e
        open_ = self.h > H_WALL
        self.pier_d = []
        for i0, i1 in self.runs(open_):
            d0, d1 = self.d[i0], self.d[i1]
            n = max(1, int(round((d1 - d0) / SPAN)))
            for k in range(n + 1):
                dd = d0 + (d1 - d0) * k / n
                if k in (0, n):
                    continue                                   # the ends sit on the abutments
                i = int(np.argmin(abs(self.d - dd)))
                self.pier_d.append(i)
                if self.rails:
                    self.wall_pier(i)
                else:
                    self.hammerhead(i)
            for i in (i0, i1):
                if (i == 0 and self.attached[0]) or (i == len(self.P) - 1 and self.attached[1]):
                    continue                                   # this end rides on the other deck's piers
                self.abutment(i, 1 if i == i0 else -1)

    def frame(self, i):
        """local frame at sample i: u = sideways, v = up, w = along"""
        c = np.array([self.P[i][0], 0.0, self.P[i][1]])
        s = np.array([self.S[i][0], 0.0, self.S[i][1]])
        t = np.array([self.T[i][0], 0.0, self.T[i][1]])
        return c, s, t

    def box(self, mat, c, s, t, u0, u1, v0, v1, w0, w1, col, a=1.0, top=True, bottom=False):
        up = np.array([0, 1.0, 0])
        P = lambda u, v, w: c + s * u + up * v + t * w
        q = self.m.quad
        q(mat, [P(u0, v0, w1), P(u1, v0, w1), P(u1, v1, w1), P(u0, v1, w1)], t, [(u0, -v0), (u1, -v0), (u1, -v1), (u0, -v1)], col, a, self.seed)
        q(mat, [P(u0, v0, w0), P(u1, v0, w0), P(u1, v1, w0), P(u0, v1, w0)], -t, [(u0, -v0), (u1, -v0), (u1, -v1), (u0, -v1)], col, a, self.seed)
        q(mat, [P(u1, v0, w0), P(u1, v0, w1), P(u1, v1, w1), P(u1, v1, w0)], s, [(w0, -v0), (w1, -v0), (w1, -v1), (w0, -v1)], col, a, self.seed)
        q(mat, [P(u0, v0, w0), P(u0, v0, w1), P(u0, v1, w1), P(u0, v1, w0)], -s, [(w0, -v0), (w1, -v0), (w1, -v1), (w0, -v1)], col, a, self.seed)
        if top:
            q(mat, [P(u0, v1, w0), P(u1, v1, w0), P(u1, v1, w1), P(u0, v1, w1)], up, [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, a * .8, self.seed)
        if bottom:
            q(mat, [P(u0, v0, w0), P(u1, v0, w0), P(u1, v0, w1), P(u0, v0, w1)], -up, [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, a * .5, self.seed)

    def column(self, c, s, t, u, top, ru=1.0, rw=.7, k=16):
        """rounded column (stadium section) from the ground to `top`"""
        m = self.m
        ring = []
        for j in range(k):
            ang = 2 * math.pi * j / k
            ring.append((math.cos(ang), math.sin(ang)))
        up = np.array([0, 1.0, 0])
        for j in range(k):
            (ca, sa), (cb, sb) = ring[j], ring[(j + 1) % k]
            pa = c + s * (u + ca * ru) + t * (sa * rw)
            pb = c + s * (u + cb * ru) + t * (sb * rw)
            nn = s * (ca + cb) / ru + t * (sa + sb) / rw; nn /= np.linalg.norm(nn)
            L = 2 * math.pi * (ru + rw) / 2 / k
            for y0, y1, col, a in ((0, .35, BLACK, .5), (.35, top, CONC, .7)):
                m.quad("concrete" if col is CONC else "paint", [pa + up * y0, pb + up * y0, pb + up * y1, pa + up * y1], nn,
                       [(j * L, -y0), ((j + 1) * L, -y0), ((j + 1) * L, -y1), (j * L, -y1)], col, a if y0 else .5, self.seed)

    def hammerhead(self, i):
        m, e = self.m, self.e
        c, s, t = self.frame(i)
        top = self.y[i] - GIRDER_D - .12                      # bearing seat
        cap_h = 1.5
        cols = [0.0] if self.W < 19 else [-self.W / 4, self.W / 4]
        for u in cols:
            self.column(c, s, t, u, top - cap_h + .2, 1.05 if len(cols) == 1 else .8, .75)
            # striped plinth (yellow / black, the city's kerb paint)
            for j in range(8):
                col = YELLOW if j % 2 == 0 else BLACK
                a_ = -1.35 + 2.7 * j / 8; b_ = a_ + 2.7 / 8
                self.box("paint", c, s, t, u + a_, u + b_, 0, .42, -1.05, 1.05, col, .55)
            # drain pipe from the cap down the column
            p0 = c + s * (u + .2) + t * (-.8) + np.array([0, top - .2, 0]); p1 = c + s * (u + .2) + t * (-.8) + np.array([0, .4, 0])
            K.tube(m, "metal", p0, p1, .08, .08, lin(70, 72, 70), .6, self.seed, k=6)
        # cap beam: wide at the top, tapered underneath
        hw_top, hw_bot = e - .6, (1.4 if len(cols) == 1 else self.W / 4 + 1.0)
        up = np.array([0, 1.0, 0]); w0, w1 = -.95, .95
        P = lambda u, v, w: c + s * u + up * v + t * w
        yt, yb, ye = top, top - cap_h, top - .7
        prof = [(-hw_top, yt), (hw_top, yt), (hw_top, ye), (hw_bot, yb), (-hw_bot, yb), (-hw_top, ye)]
        for w, n in ((w0, -t), (w1, t)):                        # front and back faces (hexagon as quads)
            m.quad("concrete", [P(-hw_top, ye, w), P(hw_top, ye, w), P(hw_top, yt, w), P(-hw_top, yt, w)], n, [(-hw_top, -ye), (hw_top, -ye), (hw_top, -yt), (-hw_top, -yt)], CONC, .7, self.seed)
            m.quad("concrete", [P(-hw_bot, yb, w), P(hw_bot, yb, w), P(hw_top, ye, w), P(-hw_top, ye, w)], n, [(-hw_bot, -yb), (hw_bot, -yb), (hw_top, -ye), (-hw_top, -ye)], CONC, .7, self.seed)
        for (ua, va), (ub, vb) in zip(prof, prof[1:] + prof[:1]):
            nn = s * (vb - va) - up * (ub - ua); nn = nn / (np.linalg.norm(nn) + 1e-9)
            if (ua, va) == (-hw_top, yt):
                nn = up
            m.quad("concrete", [P(ua, va, w0), P(ub, vb, w0), P(ub, vb, w1), P(ua, va, w1)], nn, [(ua, w0), (ub, w0), (ub, w1), (ua, w1)], CONC, .65, self.seed)
        # rubber bearings under each girder line
        ng = max(3, int(round((self.W - 2.0) / 2.3)) + 1)
        for o in np.linspace(-e + 1.3, e - 1.3, ng):
            for w in (-.5, .5):
                self.box("rubber", c, s, t, o - .3, o + .3, top, top + .12, w - .22, w + .22, RUBBER, .7)
        # expansion joint across the road above the pier
        y = self.y[i] + .015
        for a_, b_ in ([(-e + .45, -.42), (.42, e - .45)] if self.paired else [(-e + .45, e - .45)]):
            m.quad("metal", [P(a_, y, -.15), P(b_, y, -.15), P(b_, y, .15), P(a_, y, .15)], up, [(a_, -.15), (b_, -.15), (b_, .15), (a_, .15)], lin(80, 80, 78), .6, self.seed)

    def wall_pier(self, i):
        """creek bridge pier: a rounded blade wall from below the water line to the bearing shelf"""
        c, s, t = self.frame(i)
        top = self.y[i] - GIRDER_D - .12
        e = self.e
        self.box("concrete", c, s, t, -e + 1.2, e - 1.2, -2.0, top, -.8, .8, CONC, .6)
        for sgn in (1, -1):                                      # rounded cutwater ends
            self.column(c, s, t, sgn * (e - 1.2), top, .8, .8, 12)
        self.box("concrete", c, s, t, -e + .6, e - .6, top - .6, top, -1.05, 1.05, CONC, .65)   # bearing shelf
        ng = max(3, int(round((self.W - 2.0) / 2.3)) + 1)
        for o in np.linspace(-e + 1.3, e - 1.3, ng):
            self.box("rubber", c, s, t, o - .3, o + .3, top, top + .12, -.22, .22, RUBBER, .7)

    def abutment(self, i, sgn):
        """where the walled ramp ends and the open span starts: a cross wall with a bearing shelf"""
        c, s, t = self.frame(i)
        top = self.y[i] - GIRDER_D - .12
        e = self.e
        self.box("concrete", c, s, t, -e, e, 0, top, -sgn * 1.2, sgn * .2, CONC, .6)
        self.box("concrete", c, s, t, -e, e, 0, .4, sgn * .2, sgn * .9, CONC2, .45)        # footing lip

    # ------------------------------------------------------------ approach ramps
    def ramps(self):
        """reinforced-earth walls: panel grid with V-grooves, painted foot, coping under the fascia"""
        e, m = self.e, self.m
        walled = (self.h > .05) & (self.h <= H_WALL + .3)
        for i0, i1 in self.runs(walled):
            for sgn in (1, -1):
                # wall face: from the ground to the fascia bottom
                for i in range(i0, i1):
                    top0, top1 = self.y[i] - .62, self.y[i + 1] - .62
                    if top0 < .05 and top1 < .05:
                        continue
                    pa, pb = self.X(i, sgn * (e - .02), 0), self.X(i + 1, sgn * (e - .02), 0)
                    n = np.array([self.S[i][0] * sgn, 0, self.S[i][1] * sgn])
                    m.quad("concrete", [pa, pb, pb + [0, max(top1, 0), 0], pa + [0, max(top0, 0), 0]], n,
                           [(self.d[i], 0), (self.d[i + 1], 0), (self.d[i + 1], -top1), (self.d[i], -top0)], CONC, .65, self.seed)
                    # 0.5 m painted foot
                    m.quad("paint", [pa + n * .01, pb + n * .01, pb + n * .01 + [0, min(.5, max(top1, 0)), 0], pa + n * .01 + [0, min(.5, max(top0, 0)), 0]], n,
                           [(self.d[i], 0), (self.d[i + 1], 0), (self.d[i + 1], -.5), (self.d[i], -.5)], lin(90, 86, 78), .45, self.seed)
                # panel joints: vertical every 1.5 m, horizontal every 1.5 m (thin dark strips)
                for i in range(i0, i1):
                    if int(self.d[i + 1] / 1.5) != int(self.d[i] / 1.5):
                        top = self.y[i] - .62
                        if top > .6:
                            c = self.X(i, sgn * (e + .005), 0); n = np.array([self.S[i][0] * sgn, 0, self.S[i][1] * sgn]); t3 = np.array([self.T[i][0], 0, self.T[i][1]])
                            m.quad("paint", [c - t3 * .025 + [0, .5, 0], c + t3 * .025 + [0, .5, 0], c + t3 * .025 + [0, top, 0], c - t3 * .025 + [0, top, 0]], n,
                                   [(0, 0), (.05, 0), (.05, 1), (0, 1)], lin(120, 116, 110), .5, self.seed)
                for yy in np.arange(2.0, H_WALL + .1, 1.5):
                    ok = (self.y - .62 > yy + .05) & (np.arange(len(self.P)) >= i0) & (np.arange(len(self.P)) <= i1)
                    for j0, j1 in self.runs(ok):
                        self.sweep("paint", [(sgn * (e + .005), yy - .025), (sgn * (e + .005), yy + .025)], [(sgn, 0)], lin(120, 116, 110), .5, (j0, j1), absy=True)
        # painted ad panels on the tall stretch of the ramp walls (ads only, never the party posters)
        k = int(self.seed * 100) % BK.N_ADS
        for i0, i1 in self.runs(walled):
            for sgn in (1, -1):
                dd = self.d[i0] + 12
                while dd < self.d[i1] - 8:
                    i = int(np.argmin(abs(self.d - dd)))
                    if self.y[i] - .62 > 2.3:
                        n = np.array([self.S[i][0] * sgn, 0, self.S[i][1] * sgn]); r = np.cross([0, 1.0, 0], n)
                        c = self.X(i, sgn * (e + .03), 0)
                        W_, y0, y1 = 5.0, .55, 2.15
                        quad = [c - r * W_ / 2 + [0, y0, 0], c + r * W_ / 2 + [0, y0, 0], c + r * W_ / 2 + [0, y1, 0], c - r * W_ / 2 + [0, y1, 0]]
                        self.m.quad("poster", quad, n, BK.cell_uv(k), (1, 1, 1), .7, self.seed)
                        for q0, q1 in ((quad[0], quad[1]), (quad[3], quad[2]), (quad[0], quad[3]), (quad[1], quad[2])):   # painted frame
                            K.tube(self.m, "paint", q0 + n * .02, q1 + n * .02, .06, .06, lin(40, 90, 60), .7, self.seed, k=4)
                        k = (k + 5) % BK.N_ADS
                    dd += 26
        # barrier ends at street level: yellow / black chevron bands
        for i, w0, w1 in ((0, 0.0, .7), (len(self.P) - 1, -.7, 0.0)):
            if self.attached[0 if i == 0 else 1]:
                continue
            c, s_, t = self.frame(i)
            c = c + np.array([0, self.y[i], 0])
            for sgn in (1, -1):
                u0, u1 = sorted((sgn * (e - .47), sgn * (e + .02)))
                for k in range(4):
                    self.box("paint", c, s_, t, u0, u1, .06 + k * .25, .31 + k * .25, w0 - .01, w1 + .01, YELLOW if k % 2 == 0 else BLACK, .7)

    # ------------------------------------------------------------ lamps
    def lamps(self):
        m = self.m
        every = 34.0
        k = 0
        for i in range(1, len(self.P) - 1):
            if int(self.d[i] / every) == int(self.d[i - 1] / every) or self.d[i] < 15 or self.d[i] > self.L - 15:
                continue
            if not (self.keep[1][i] and self.keep[-1][i]):
                continue
            k += 1
            if self.paired:
                self.lamp(i, 0.0, (1, -1), 10.5)
            elif self.rails:
                for sgn in (1, -1):
                    self.lamp(i, sgn * (self.e - .2), (-sgn,), 8.0, deco=True)
            else:
                sgn = 1 if k % 2 else -1
                self.lamp(i, sgn * (self.e - .12), (-sgn,), 10.0)

    def lamp(self, i, o, arms, H, deco=False):
        m = self.m
        base = self.X(i, o, self.y[i] + (.95 if not self.rails else .55))
        up = np.array([0, 1.0, 0]); s = np.array([self.S[i][0], 0, self.S[i][1]]); t = np.array([self.T[i][0], 0, self.T[i][1]])
        K.tube(m, "metal", base, base + up * H, .13, .07, STEEL, .75, self.seed, k=8)
        self.box("metal", base, s, t, -.22, .22, -.05, .5, -.22, .22, STEEL, .7)            # base plate / door box
        for a in arms:
            p0 = base + up * (H - .6); p1 = p0 + s * a * 1.9 + up * .45
            K.tube(m, "metal", p0, p1, .055, .045, STEEL, .75, self.seed, k=6)
            hc = p1 + s * a * .35
            self.box("lamp", hc, s, t, -.42, .42, -.05, .12, -.2, .2, lin(90, 94, 98), .8, bottom=True)
            g = hc + np.array([0, -.06, 0])
            m.quad("glow", [g + s * -.36 + t * -.15, g + s * .36 + t * -.15, g + s * .36 + t * .15, g + s * -.36 + t * .15], -up,
                   [(0, 0), (1, 0), (1, 1), (0, 1)], lin(255, 236, 200), 1, self.seed)
        if deco:                                                   # bridge lamps: a ring collar and a finial
            K.tube(m, "metal", base + up * 2.5, base + up * 2.7, .16, .16, STEEL, .7, self.seed, k=8)
            K.tube(m, "metal", base + up * H, base + up * (H + .5), .07, .01, STEEL, .7, self.seed, k=6)

    # ------------------------------------------------------------ footprint (for cutting the old decks out of the map)
    def footprint(self, origin, pad=1.0):
        o = np.asarray(origin, float)
        L_ = self.P + self.S * (self.e + pad) + o
        R_ = self.P - self.S * (self.e + pad) + o
        return [[round(float(x), 2), round(float(y), 2)] for x, y in np.concatenate([L_, R_[::-1], L_[:1]])]

    def build(self):
        self.deck(); self.girders(); self.ramps(); self.piers(); self.lamps()
        return self


# ---------------------------------------------------------------- groups to build
# ids index build/mapplan/karachi.json "structures"; two ids = the two one-way carriageways of one deck.
# Slip roads list after the decks they join (their attached end takes that deck's height).
GROUPS = {
    # the Clifton hero zone + the two creek bridges that join Saddar to Clifton across the gap
    "clifton": [
        dict(name="Gizri", ids=[19, 20], level=7.0),
        dict(name="Icon", ids=[14], level=6.8),
        dict(name="CliftonBridge", ids=[5, 11], level=7.5, rails=True),
        dict(name="LillyBridge", ids=[22, 23], level=7.5, rails=True),
    ],
    # Gulshan / University Road side (the Mazar district block)
    "mazar": [
        dict(name="RashidMinhasN", ids=[60], level=7.0, oneway=True),
        dict(name="RashidMinhasS", ids=[65], level=7.0, oneway=True),
        dict(name="UniversityRd", ids=[61, 62], level=7.0),
        dict(name="GulshanChowrangi", ids=[66, 67], level=6.8),
        dict(name="MinhasLink", ids=[7, 8], level=6.8),
        dict(name="UniExit", ids=[63], level=7.0),
        dict(name="UniEntry", ids=[64], level=7.0),
    ],
    # Shahrah-e-Faisal / airport side
    "airport": [
        dict(name="Balouch", ids=[0, 13], level=7.2),
        dict(name="BalouchRampSE", ids=[3], level=7.2),
        dict(name="BalouchOffRamp", ids=[2], level=7.2),
        dict(name="BalouchLink", ids=[24], level=7.2),
        dict(name="ShaheedEMillat", ids=[17, 18], level=7.0),
        dict(name="Karsaz", ids=[30, 31], level=7.0),
        dict(name="ShahFaisalColony", ids=[49, 56], level=7.0),
        dict(name="SFCRampA", ids=[50], level=7.0),
        dict(name="SFCRampB", ids=[51], level=7.0),
        dict(name="SFCRampC", ids=[57], level=7.0),
        dict(name="SFCRampD", ids=[58], level=7.0),
        dict(name="StarGate", ids=[34, 35], level=6.8),
        dict(name="NathaKhan", ids=[53, 54], level=7.5, rails=True),
        dict(name="DepartureTerminal", ids=[47], level=6.5, oneway=True),
    ],
}


DISTRICT = {"clifton": "clifton", "mazar": "mazar", "airport": "airport"}
HOUSES = "--no-houses" not in sys.argv


def Polygon_(st, O):
    from shapely.geometry import Polygon
    return Polygon(np.asarray(st.polygon().exterior.coords) + np.asarray(O))


def main(group):
    from shapely.geometry import LineString, Point
    KJ = json.loads((ROOT / "build/mapplan/karachi.json").read_text())
    S = KJ["structures"]
    out = ROOT / "build/hero" / f"flyovers_{group}"
    out.mkdir(parents=True, exist_ok=True)
    prev = json.loads((out / "layout.json").read_text()) if (out / "layout.json").exists() else {}
    for f in out.glob("*.glb"):
        if HOUSES or not f.stem.startswith("FH_"):           # --no-houses keeps the last built houses
            f.unlink()
    allp = np.concatenate([np.asarray(S[i]["pts"], float) for g in GROUPS[group] for i in g["ids"]])
    O = [round(float(v)) for v in allp.mean(0)]
    # 1) lay out every deck
    sts, raw, high = [], [], []
    for k, g in enumerate(GROUPS[group]):
        lines = [S[i]["pts"] for i in g["ids"]]
        hw = S[g["ids"][0]]["hw"]
        pts, sep = centreline(lines)
        st = Struct(K.Mesh(), pts, O, hw, paired=len(lines) > 1, level=g["level"], seed=k * .13, rails=g.get("rails", False), sep=sep,
                    oneway=g.get("oneway", False))
        st.name, st.sep = g["name"], sep
        sts.append(st)
        for ln in lines:                                       # the map built its own decks on the raw OSM lines: cut those too
            raw.append([[round(x, 2), round(y, 2)] for x, y in LineString(ln).buffer(CARRIAGE.get(hw, 7.5) / 2 + 2.5, cap_style="flat").exterior.coords])
            high.append([[round(x, 2), round(y, 2)] for x, y in LineString(ln).buffer(11.0, cap_style="flat").exterior.coords])
    # 2) slip roads: an end that lands on an earlier deck starts at that deck's height
    for k, st in enumerate(sts):
        for end, i in ((0, 0), (1, len(st.P) - 1)):
            for o in sts[:k]:
                h, dist, _ = o.height_at(st.P[i])
                if dist < o.e + 2 and h > 1.0:
                    st.attached[end] = float(h)
                    break
        if any(st.attached):
            st.profile()
    # 3) barrier gaps where two decks overlap at about the same height
    polys = [st.polygon() for st in sts]
    for a_, st in enumerate(sts):
        for sgn in (1, -1):
            q = st.P + st.S * sgn * (st.e - .2)
            for b_, o in enumerate(sts):
                if a_ == b_ or not polys[b_].intersects(polys[a_]):
                    continue
                inside = np.array([polys[b_].contains(Point(x, y)) for x, y in q])
                for i in np.flatnonzero(inside):
                    if abs(o.height_at(q[i])[0] - st.h[i]) < 1.6:
                        st.keep[sgn][i] = False
    # 4) build + write
    meshes, foot, cams, line = [], [], [], None
    for st in sts:
        st.build()
        nm = f"FO_{st.name}"
        w = GLBWriter(); w.mesh(nm, st.m.prims()); w.write(out / f"{nm}.glb")
        meshes.append(nm); foot.append(st.footprint(O))
        gaps = sum(int((~st.keep[s_]).sum()) for s_ in (1, -1))
        print(f"{nm}: {st.L:.0f} m, deck {st.W:.1f} m, top {st.H:.1f} m, ends {st.attached}, {len(st.pier_d)} piers, {gaps * STEP:.0f} m barrier gaps, {st.m.ntris():,} tris (pair sep {st.sep:.1f})")
        P = st.P + np.asarray(O); im = len(P) // 2; ia = int(np.argmin(abs(st.d - min(60, st.L * .15))))
        def pos(i, o, h):
            q = P[i] + st.S[i] * o
            return [round(float(q[0]), 2), round(float(q[1]), 2), round(float(h), 2)]
        ahead = min(len(P) - 1, ia + 40)
        pi = st.pier_d[len(st.pier_d) // 2] if st.pier_d else im
        cams += [dict(name=f"{st.name}_drive", pos=pos(max(0, ia - 25), -st.e / 3, st.y[max(0, ia - 25)] + 1.6), target=pos(ahead, -st.e / 4, st.y[ahead] + 1.2), lens=22),
                 dict(name=f"{st.name}_under", pos=pos(im, st.e + 9, 1.7), target=pos(min(len(P) - 1, im + 25), 0, 5.0), lens=18),
                 dict(name=f"{st.name}_side", pos=pos(im, st.e + 70, 9), target=pos(im, 0, st.H * .6), lens=24),
                 dict(name=f"{st.name}_pier", pos=pos(max(0, pi - 6), st.e + 7, 1.6), target=pos(pi, 0, 3.6), lens=20),
                 dict(name=f"{st.name}_ramp", pos=pos(min(len(P) - 1, 34), st.e + 11, 1.7), target=pos(min(len(P) - 1, 44), st.e, 2.0), lens=24),
                 dict(name=f"{st.name}_air", pos=pos(max(0, im - 60), st.e + 55, 45), target=pos(im, 0, 0), lens=24)]
        if line is None:
            line = [P[0].tolist(), P[-1].tolist()]
    # front-row buildings rebuilt in Burns Road detail, cut back from the decks
    originals = [] if HOUSES else prev.get("originals", [])
    if not HOUSES:
        meshes += sorted(f.stem for f in out.glob("FH_*.glb"))
    if HOUSES:
        import corridor_houses as CH
        hm, originals = CH.houses([st.P + np.asarray(O) for st in sts], [Polygon_(st, O) for st in sts], DISTRICT[group], O)
        for k_, m_ in hm.items():
            nm = f"FH_{k_}"
            w = GLBWriter(); w.mesh(nm, m_.prims()); w.write(out / f"{nm}.glb"); meshes.append(nm)
    # map chunks around the structures for context in the Blender preview (cut versions once strip_chunks has run)
    W = json.loads((ROOT / "build/unreal/world.json").read_text())
    ctx = []
    for c in W["chunks"]:
        if "file" not in c:
            continue
        cx, cs_ = c["east"] + 200, c["south"] + 200
        if any(min(np.hypot(np.asarray(fp)[:, 0] - cx, np.asarray(fp)[:, 1] - cs_)) < 330 for fp in foot):
            stem = Path(c["file"]).stem; sp = out / "strip" / f"{stem}_flyovers_{group}.glb"
            ctx.append(dict(glb=str(sp if sp.exists() else ROOT / "build/unreal" / c["file"]), e=c["east"], s=c["south"], yaw=0))
    layout = dict(origin=O, half=4, prefix="FO_", meshes=meshes, clear=[], corridor=[], corridors=foot, raised=foot + raw, raised_high=high, originals=originals, lots=[],
                  extras=[], instances=[], shops=CH.SHOP_INSTANCES if HOUSES else prev.get("shops", []), line=line, no_collision=[], proxy_prefix="none", remove_setpieces=[], cams=cams,
                  preview_towers=ctx, preview_ground=True)
    (out / "layout.json").write_text(json.dumps(layout))
    print("->", out, len(ctx), "context chunks")


if __name__ == "__main__":
    for g_ in ([a for a in sys.argv[1:] if not a.startswith("--")] or ["clifton"]):
        main(g_)
