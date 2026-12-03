"""Road dressing for the ordinary city (docs/city-roads-roadmap.md, R1-R9). Changes no existing file.
Per map chunk an overlay mesh (chunk space) with:
  asphalt  patch repairs, utility trenches, oil stains, crack ribbons (vertex-tinted MI_Asphalt)   y 0.0925-0.0932
  dirt     potholes and dust drifted along the road edge (vertex-tinted MI_Dirt)                     y 0.0932-0.0938
  marking  zebra crossings + stop lines at main junctions (y 0.0958), yellow / black kerb paint skins
  wire     overhead cables on shop streets outside Saddar (Saddar has them in the chunks already)
and instances (roads.json): manholes, drain grates, speed breakers, Jersey barriers, median bushes, signals, road signs,
bus shelters, billboards, poles.
  tools/.venv/bin/python tools/city/dress_roads.py [--only SM_Chunk_a,SM_Chunk_b] [--area e0,s0,e1,s1]"""
import argparse
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import substring, unary_union
from shapely.prepared import prep
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
BLD = D.BLD
MAIN = BLD.MAIN
CAR_SKIP = set(BLD.FOOT)
Y_PATCH, Y_CRACK, Y_POT, Y_DUST, Y_ZEBRA = 0.0925, 0.0931, 0.0933, 0.0937, 0.0958
WEAR = {"karachi-saddar": 1.0, "karachi-mazar": .85, "karachi-seaview": .6, "karachi-airport": .45}
DUSTY = {"karachi-seaview": 1.5, "karachi-airport": 1.3}


def wear_of(c):
    return max([WEAR.get(r, .7) for r in c.get("regions", [])] or [.7])


def dust_of(c):
    return max([DUSTY.get(r, 1.0) for r in c.get("regions", [])] or [1.0])


def left_es(d):
    """left-hand side of a travel direction given in world (east, south)"""
    return np.array([d[1], -d[0]])


class Overlay:
    def __init__(self, c):
        self.c = c
        self.p = {}

    def _prim(self, mat):
        return self.p.setdefault(mat, dict(pos=[], col=[], idx=[], n=0))

    def tris(self, mat, P, col, I):
        """P: (n, 3) world (east, y, south); I: (m, 3) indices; col sRGB rgb (or rgba: alpha = cleanliness in M_Hero)"""
        pr = self._prim(mat)
        P = np.asarray(P, float)
        pr["pos"].append(P - [self.c["east"], 0, self.c["south"]])
        pr["col"].append(np.tile(list(col)[:4] + [255] * (4 - len(col)), (len(P), 1)))
        pr["idx"].append(np.asarray(I) + pr["n"])
        pr["n"] += len(P)

    def ribbon(self, mat, pts, width, y, col, w2=None):
        """flat strip along pts (world east, south); width (scalar or per point) across; w2: width on the other side"""
        pts = np.asarray(pts, float)
        if len(pts) < 2:
            return
        d = np.gradient(pts, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        n = np.column_stack([-d[:, 1], d[:, 0]])
        wa = np.broadcast_to(np.asarray(width, float), (len(pts),))
        wb = wa if w2 is None else np.broadcast_to(np.asarray(w2, float), (len(pts),))
        L, R = pts + n * wa[:, None] / (1 if w2 is not None else 2), pts - n * wb[:, None] / (1 if w2 is not None else 2)
        P = np.empty((2 * len(pts), 3))
        P[0::2, 0], P[0::2, 2], P[1::2, 0], P[1::2, 2] = L[:, 0], L[:, 1], R[:, 0], R[:, 1]
        P[:, 1] = y
        k = np.arange(len(pts) - 1) * 2
        I = np.concatenate([np.column_stack([k, k + 1, k + 2]), np.column_stack([k + 1, k + 3, k + 2])])
        self.tris(mat, P, col, I)

    def blob(self, mat, cen, rad, y, col, rng, k=10, rough=.35):
        a = np.linspace(0, 2 * math.pi, k, endpoint=False) + rng.uniform(0, 1)
        r = rad * (1 + rough * np.array([rng.uniform(-1, 1) for _ in range(k)]))
        P = np.zeros((k + 1, 3))
        P[0] = [cen[0], y, cen[1]]
        P[1:, 0], P[1:, 2], P[1:, 1] = cen[0] + r * np.cos(a), cen[1] + r * np.sin(a), y
        I = np.array([[0, 1 + i, 1 + (i + 1) % k] for i in range(k)])
        self.tris(mat, P, col, I)

    def poly(self, mat, g, y, col):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type != "Polygon" or q.area < 1e-3:
                continue
            tri = shapely.delaunay_triangles(q, only_edges=False)
            ts = [t for t in tri.geoms if q.contains(t.representative_point())]
            if not ts:
                continue
            C_ = np.array([np.asarray(t.exterior.coords)[:3] for t in ts])
            P = np.zeros((len(ts) * 3, 3))
            P[:, 0], P[:, 2], P[:, 1] = C_[:, :, 0].ravel(), C_[:, :, 1].ravel(), y
            self.tris(mat, P, col, np.arange(len(P)).reshape(-1, 3))

    def quad3(self, mat, A, col):
        """one upright / free quad, A: 4 x (east, y, south)"""
        self.tris(mat, np.asarray(A, float), col, np.array([[0, 1, 2], [0, 2, 3]]))

    def write(self, path):
        prims = []
        for mat, pr in sorted(self.p.items()):
            if not pr["n"]:
                continue
            pos = np.concatenate(pr["pos"]).astype(np.float32)
            idx = np.concatenate(pr["idx"]).astype(np.uint32)
            col = np.concatenate(pr["col"]).astype(np.uint8)
            # face normals (all overlay faces are flat or upright quads): accumulate per vertex
            T = pos[idx]
            fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            flip = fn[:, 1] < -1e-12                                   # flats point up
            idx[flip] = idx[flip][:, [0, 2, 1]]
            fn[flip] *= -1
            nrm = np.zeros_like(pos)
            for k in range(3):
                np.add.at(nrm, idx[:, k], fn)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
            uv = (pos[:, [0, 2]] + [self.c["east"], self.c["south"]]) / 6.0
            prims.append(dict(pos=pos, nrm=nrm, uv0=(uv % 1000).astype(np.float32), col=col, idx=idx.ravel(), material=(mat, {})))
        if not prims:
            return 0
        w = D.E.GLBWriter()
        w.mesh(path.stem, prims)
        path.parent.mkdir(parents=True, exist_ok=True)
        w.write(path)
        return sum(len(p["idx"]) // 3 for p in prims)


def along(ln, step, rng, phase=None):
    d = rng.uniform(0, step) if phase is None else phase
    while d < ln.length:
        p = ln.interpolate(d)
        q = ln.interpolate(min(d + .5, ln.length))
        p0 = ln.interpolate(max(d - .5, 0))
        t = np.array([q.x - p0.x, q.y - p0.y])
        nt = np.linalg.norm(t)
        if nt > 1e-6:
            yield d, np.array([p.x, p.y]), t / nt
        d += step * rng.uniform(.6, 1.4)


def chunk_dress(W, c, cache):
    rng = D.rng_for("roads", c["name"])
    tar, kerbs, side = cache(c)
    if tar.is_empty:
        return None, [], Counter()
    cb = box(c["east"], c["south"], c["east"] + 400, c["south"] + 400)
    tarP = prep(tar)
    roads = [r for r in W.chunk_roads(c) if r[1] not in CAR_SKIP]
    J = W.chunk_junctions(c)
    jpts = [(np.array([p.x, p.y]), r, arms) for p, r, arms in J]
    jtree = shapely.STRtree([p for p, _, _ in J]) if J else None
    def near_junction(pt, extra=0.0):
        if jtree is None:
            return False
        for k in jtree.query(Point(*pt).buffer(40)):
            if np.hypot(*(jpts[k][0] - pt)) < jpts[k][1] + extra:
                return True
        return False
    ov = Overlay(c)
    items = []
    stat = Counter()
    wear, dust = wear_of(c), dust_of(c)
    respect = cache.respect
    def on_tar(pt):
        return tarP.contains(Point(*pt))
    def inside(pt):
        return cb.contains(Point(*pt))
    # ---------------------------------------------------------------- R1 surface wear along every car road
    for ln, hw, w, ow, ridx in roads:
        main = hw in MAIN
        svc = hw == "service"
        k_road = (0.55 if main else 1.0) * wear * (0.5 if svc else 1.0)
        base = (118, 118, 122) if main else (136, 134, 132)
        for d, p, t in along(ln, 14.0, rng):
            if not inside(p):
                continue
            n = np.array([-t[1], t[0]])
            r = rng.random()
            if r < .16 * k_road:                                      # patch repair over a wheel track
                u = rng.choice((-1, 1)) * w / 4 * rng.uniform(.6, 1.3)
                L, Wd = rng.uniform(1.2, 5.5), rng.uniform(.8, 2.2)
                th = math.atan2(t[1], t[0]) + rng.uniform(-.06, .06)
                cen = p + n * u
                ca, sa = math.cos(th), math.sin(th)
                rect = Polygon([cen + np.array([ca, sa]) * x + np.array([-sa, ca]) * z for x, z in
                                ((-L / 2, -Wd / 2), (L / 2, -Wd / 2), (L / 2, Wd / 2), (-L / 2, Wd / 2))])
                g = rect.intersection(tar)
                if not g.is_empty:
                    f = rng.uniform(.62, .8) if rng.random() < .6 else rng.uniform(1.03, 1.1)
                    ov.poly("asphalt", g, Y_PATCH, tuple(int(min(255, x * f)) for x in base))
                    stat["patch"] += 1
            elif r < .19 * k_road and not svc:                        # utility trench: long strip near an edge or across
                if rng.random() < .55:
                    u = rng.choice((-1, 1)) * (w / 2 - rng.uniform(.9, 1.8))
                    L = rng.uniform(8, 35)
                    s = ln.offset_curve(u) if abs(u) > .1 else ln
                    try:
                        seg = substring(s, max(0, s.project(Point(*(p + n * u)))), min(s.length, s.project(Point(*(p + n * u))) + L))
                    except Exception:
                        continue
                    if seg.length > 2:
                        g = seg.buffer(rng.uniform(.3, .45), cap_style="flat").intersection(tar)
                        ov.poly("asphalt", g, Y_PATCH, tuple(int(x * rng.uniform(.58, .7)) for x in base))
                        stat["trench"] += 1
                else:
                    a, b = p + n * (w / 2 + 1), p - n * (w / 2 + 1)
                    g = LineString([a, b]).buffer(rng.uniform(.35, .5), cap_style="flat").intersection(tar)
                    ov.poly("asphalt", g, Y_PATCH, tuple(int(x * rng.uniform(.6, .72)) for x in base))
                    stat["trench"] += 1
            if rng.random() < .22 * k_road * 1.6:                     # longitudinal crack
                u = rng.choice((0.0, -w / 4, w / 4)) + rng.uniform(-.4, .4)
                L = rng.uniform(4, 18)
                th = math.atan2(t[1], t[0])
                m_ = int(L / .6) + 1
                xs = np.linspace(0, L, m_)
                off = np.cumsum([rng.uniform(-.07, .07) for _ in range(m_)])
                pts = p + n * u + np.outer(xs, t) + np.outer(off, n)
                ok = shapely.contains_xy(tar, pts[:, 0], pts[:, 1])
                if ok.all():
                    ov.ribbon("asphalt", pts, rng.uniform(.025, .05), Y_CRACK, (44, 43, 42))
                    stat["crack"] += 1
            if rng.random() < .3 * k_road:                            # transverse crack
                span = w * rng.uniform(.3, .95)
                u0 = rng.uniform(-w / 2 + .3, w / 2 - .3 - span) if span < w - .6 else -w / 2 + .3
                m_ = int(span / .5) + 2
                zs = np.linspace(u0, u0 + span, m_)
                off = np.cumsum([rng.uniform(-.06, .06) for _ in range(m_)])
                pts = p + np.outer(zs, n) + np.outer(off, t)
                ok = shapely.contains_xy(tar, pts[:, 0], pts[:, 1])
                if ok.sum() >= 2:
                    pts = pts[ok]
                    ov.ribbon("asphalt", pts, rng.uniform(.02, .04), Y_CRACK, (46, 45, 44))
                    stat["crack"] += 1
            if rng.random() < .1 * k_road * (1.6 if not main else 1.0):   # pothole with broken rim
                u = rng.choice((-1, 1)) * rng.uniform(w / 4, w / 2 - .5)
                cen = p + n * u
                if on_tar(cen):
                    rad = rng.uniform(.25, .7)
                    ov.blob("asphalt", cen, rad * 1.45, Y_PATCH + .0003, tuple(int(x * 1.05) for x in base), rng, 9, .3)
                    ov.blob("dirt", cen, rad, Y_POT, (88, 78, 64), rng, 10, .35)
                    stat["pothole"] += 1
            if rng.random() < .1 * (1.0 if main else .6):             # oil stain in a lane
                u = rng.choice((-1, 1)) * rng.uniform(.5, w / 2 - .6)
                cen = p + n * u
                if on_tar(cen):
                    ov.blob("asphalt", cen, rng.uniform(.25, .8), Y_CRACK + .0002, (70, 68, 66), rng, 9, .45)
                    stat["stain"] += 1
            if not svc and rng.random() < .35 and not near_junction(p, 4):   # manhole
                u = rng.uniform(-w / 3, w / 3)
                cen = p + n * u
                if on_tar(cen) and rng.random() < (.4 if main else .3):
                    items.append(D.item("DK_Manhole", cen[0], cen[1], .088, t, tint=0x262524))
                    stat["manhole"] += 1
    # ---------------------------------------------------------------- dust along the tarmac edge (not on chunk borders)
    edge = tar.boundary.difference(cb.exterior.buffer(.08))
    for part in getattr(edge, "geoms", [edge]):
        if part.geom_type != "LineString" or part.length < 3:
            continue
        nseg = max(2, int(part.length / .5))
        pts = np.array([part.interpolate(i / nseg, normalized=True).coords[0] for i in range(nseg + 1)])
        d = np.gradient(pts, axis=0)
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        n = np.column_stack([-d[:, 1], d[:, 0]])
        probe = pts + n * .25
        inn = shapely.contains_xy(tar, probe[:, 0], probe[:, 1])
        n[~inn] *= -1
        # smooth random width: dust heaps up in patches; more on lanes without kerbs
        k_ = np.cumsum([rng.uniform(-1, 1) for _ in range(len(pts))])
        kn = min(9, len(k_))
        k_ = np.convolve(k_ - np.linspace(k_[0], k_[-1], len(k_)), np.ones(kn) / kn, "same")
        wid = np.clip(.45 * dust + .35 * k_ / (np.abs(k_).max() + 1e-6) + np.array([rng.uniform(-.08, .08) for _ in pts]), .05, 1.6)
        inner = pts + n * wid[:, None]
        ok = shapely.contains_xy(tar, inner[:, 0], inner[:, 1])
        start = None
        for i in range(len(pts) + 1):
            if i < len(pts) and ok[i]:
                start = i if start is None else start
                continue
            if start is not None and i - start >= 3:
                seg = slice(start, i)
                P = np.empty((2 * (i - start), 3))
                o = pts[seg] + n[seg] * .02
                P[0::2, 0], P[0::2, 2] = o[:, 0], o[:, 1]
                P[1::2, 0], P[1::2, 2] = inner[seg][:, 0], inner[seg][:, 1]
                P[:, 1] = Y_DUST
                kk = np.arange(i - start - 1) * 2
                ov.tris("dirt", P, (178, 160, 128), np.concatenate([np.column_stack([kk, kk + 1, kk + 2]), np.column_stack([kk + 1, kk + 3, kk + 2])]))
                stat["dust_m"] += int((i - start) * .5)
            start = None
    # ---------------------------------------------------------------- R3 kerb paint near main junctions and on medians
    main_j = [(p, r, arms) for p, r, arms in jpts if sum(1 for a in arms if a[0] in MAIN and a[1] >= 10) >= 2]
    mjt = shapely.STRtree([Point(*p) for p, _, _ in main_j]) if main_j else None
    for run in kerbs:
        if len(run) < 2:
            continue
        nr = D.run_normal(run, tar)
        seglen = np.linalg.norm(np.diff(run, axis=0), axis=1)
        cum = np.concatenate([[0], np.cumsum(seglen)])
        back = (run[:-1] + run[1:]) / 2 - nr * 3.2                   # tarmac behind the kerb within 3 m: a median
        median = shapely.contains_xy(tar, back[:, 0], back[:, 1])
        for i in range(len(run) - 1):
            mid = (run[i] + run[i + 1]) / 2
            near_mj = mjt is not None and any(np.hypot(*(main_j[k][0] - mid)) < main_j[k][1] + 28 for k in mjt.query(Point(*mid).buffer(80)))
            if not (near_mj or median[i]):
                continue
            a, b, n = run[i], run[i + 1], nr[i]
            L = seglen[i]
            s0 = cum[i]
            cuts = [0.0] + [x - s0 for x in np.arange(math.ceil(s0), cum[i + 1]) if 0 < x - s0 < L] + [L]
            t = (b - a) / max(L, 1e-9)
            for u0, u1 in zip(cuts[:-1], cuts[1:]):
                k = int(math.floor(s0 + (u0 + u1) / 2))
                hsh = D.h01(c["name"], round(a[0], 1), k)
                if hsh < .04:
                    continue
                col = (150, 148, 140) if hsh < .12 else ((214, 170, 40) if k % 2 == 0 else (34, 33, 32))
                if col[0] == 214:
                    f = .7 + .3 * D.h01(k, "y")
                    col = tuple(int(x * f) for x in col)
                p0, p1 = a + t * u0 + n * .004, a + t * u1 + n * .004
                ov.quad3("marking", [[p0[0], .09, p0[1]], [p1[0], .09, p1[1]], [p1[0], .2635, p1[1]], [p0[0], .2635, p0[1]]], col)
                q0, q1 = p0 - n * .13, p1 - n * .13
                ov.quad3("marking", [[p0[0], .2635, p0[1]], [p1[0], .2635, p1[1]], [q1[0], .2635, q1[1]], [q0[0], .2635, q0[1]]], col)
                stat["kerb_paint_m"] += u1 - u0
    stat["kerb_paint_m"] = int(stat["kerb_paint_m"])
    # ---------------------------------------------------------------- R4 zebras + stop lines, R6 signals at main junctions
    for p, r, arms in main_j:
        if not inside(p):
            continue
        seen = []
        for hw, w, ow, v in arms:
            if w < 6 or any(v @ s > .97 for s in seen):
                continue
            seen.append(v)
            nrm = np.array([-v[1], v[0]])
            z0 = p + v * (r + 1.2)
            for k in range(int((w - .8) / 1.0)):                     # stripes 0.5 m wide, 3 m long, 1 m pitch
                u = -w / 2 + .4 + .25 + k * 1.0
                a = z0 + nrm * u
                g = LineString([a, a + v * 3.0]).buffer(.25, cap_style="flat").intersection(tar)
                ov.poly("marking", g, Y_ZEBRA, (232, 232, 224))
            stat["zebra"] += 1
            sl = z0 + v * 4.2
            lft = left_es(-v)
            a, b = (sl - lft * (w / 2 - .3), sl + lft * (w / 2 - .3)) if ow else (sl, sl + lft * (w / 2 - .3))
            g = LineString([a, b]).buffer(.18, cap_style="flat").intersection(tar)
            ov.poly("marking", g, Y_ZEBRA, (232, 232, 224))
            if w >= 8:                                                # signal post at the inbound kerb, head facing +v
                for out in (1.2, 2.0, 3.0):
                    q = p + v * (r + .6) + lft * (w / 2 + out)
                    if not on_tar(q) and not respect.contains(Point(*q)):
                        items.append(D.item("DK_SignalArm" if w >= 12 else "DK_Signal", q[0], q[1], .26 if side.contains(Point(*q)) else 0, v))
                        stat["signal"] += 1
                        break
                q = p + v * (r + 10.5) + lft * (w / 2 + 1.0)             # caution sign before the crossing
                if not on_tar(q) and D.h01(c["name"], "caution", round(q[0])) < .5:
                    items.append(D.item("DK_Sign_caution", q[0], q[1], .26 if side.contains(Point(*q)) else 0, v))
                    stat["sign"] += 1
            q = p + v * (r + 22) + lft * (w / 2 + .9)                  # no-parking sign leaving the junction
            if not on_tar(q) and D.h01(c["name"], "np", round(q[1])) < .45:
                items.append(D.item("DK_Sign_noparking", q[0], q[1], .26 if side.contains(Point(*q)) else 0, -v))
                stat["sign"] += 1
    # ---------------------------------------------------------------- R8 speed breakers on residential arms
    for p, r, arms in jpts:
        if not inside(p):
            continue
        for hw, w, ow, v in arms:
            if hw in MAIN or hw == "service" or not 4.5 <= w <= 10.5 or D.h01(c["name"], round(p[0], 1), round(v[0], 2)) > .3 * wear:
                continue
            q = p + v * (r + rng.uniform(10, 18))
            if on_tar(q) and not near_junction(q, 3):
                wm = min((5, 6.5, 8, 10), key=lambda x: abs(x - w))
                items.append(D.item(f"DK_Breaker{int(wm * 10)}", q[0], q[1], .087, v, sa=w / wm * .98))
                stat["breaker"] += 1
    # ---------------------------------------------------------------- R5 dual roads: Jersey barriers or median bushes; R9, R7 along main roads
    ones = [(ln, hw, w, ow, ri) for ln, hw, w, ow, ri in roads if hw in MAIN and ow and w >= 6]
    otree = shapely.STRtree([o[0] for o in ones]) if ones else None
    for ia, (ln, hw, w, ow, ri) in enumerate(ones):
        for d, pnt, t in along(ln, 3.0, rng, phase=1.5):
            if not inside(pnt) or near_junction(pnt, 6):
                continue
            n = np.array([-t[1], t[0]])
            for s in (1, -1):
                qa = pnt + n * s * w / 2
                for k in otree.query(Point(*qa).buffer(10)):
                    if ones[k][4] <= ri:
                        continue
                    lb, hb, wb, _, _ = ones[k]
                    gap = lb.distance(Point(*qa)) - wb / 2
                    if gap > 9 or lb.distance(Point(*pnt)) < wb / 2 + w / 2 - .8:
                        continue
                    pb = lb.interpolate(lb.project(Point(*qa)))
                    vb = np.array([pb.x, pb.y]) - pnt
                    if vb @ (n * s) <= 0:
                        continue
                    qb = np.array([pb.x, pb.y]) - (n * s) * wb / 2
                    mid = (qa + qb) / 2
                    if gap < .3:
                        if D.h01(c["name"], round(d / 40)) < .08:      # a U-turn gap now and then
                            continue
                        items.append(D.item("DK_JerseyP" if D.h01(ri, round(d / 300)) < .4 * wear else "DK_Jersey", mid[0], mid[1], 0.09, n, ))
                        stat["jersey"] += 1
                    elif gap >= 1.4 and d % 7.0 < 3.0 and side.contains(Point(*mid)):
                        items.append(D.item("P:SM_Bush", mid[0], mid[1], .26, t, so=.8, sa=.8, su=.7))
                        stat["median_bush"] += 1
                    break
    for ln, hw, w, ow, ri in roads:
        if hw not in MAIN or w < 8:
            continue
        dirs = (1,) if ow else (1, -1)
        for sgn in dirs:
            for d, pnt, t in along(ln, 340.0, D.rng_for("sign", ri, sgn), phase=None):
                tv = t * sgn
                q = pnt + left_es(tv) * (w / 2 + .8)
                if inside(q) and not on_tar(q) and not near_junction(q, 15):
                    items.append(D.item("DK_Sign_speed40", q[0], q[1], .26 if side.contains(Point(*q)) else 0, -tv))
                    stat["sign"] += 1
            for d, pnt, t in along(ln, 620.0, D.rng_for("bus", ri, sgn), phase=None):
                tv = t * sgn
                lf = left_es(tv)
                q = pnt + lf * (w / 2 + 1.55)
                if inside(q) and side.contains(Point(*q)) and side.contains(Point(*(q + lf * .9))) and not near_junction(q, 25):
                    items.append(D.item(f"DK_Shelter{int(D.h01(ri, d) * 3)}", q[0], q[1], .26, -lf))
                    stat["shelter"] += 1
        if w >= 11 and hw in ("trunk", "primary", "secondary"):
            for d, pnt, t in along(ln, 300.0, D.rng_for("bb", ri), phase=None):
                s = 1 if D.h01(ri, round(d)) < .5 else -1
                n = np.array([-t[1], t[0]]) * s
                q = pnt + n * (w / 2 + 2.5 + 3.2)
                if inside(q) and not on_tar(q) and not side.contains(Point(*q)) and not cache.built(c, q, 3.6) and not respect.distance(Point(*q)) < 30:
                    items.append(D.item(f"DK_Billboard{int(D.h01(ri, d, 'a') * 4)}", q[0], q[1], 0, t))
                    stat["billboard"] += 1
    # ---------------------------------------------------------------- poles + cables on shop streets outside Saddar
    if "karachi-saddar" not in c.get("regions", []):
        shops = cache.shops(c)
        if len(shops):
            st = shapely.STRtree(shapely.points(shops))
            for ln, hw, w, ow, ri in roads:
                if hw in ("service",) or ln.length < 40:
                    continue
                k = len(st.query(ln.buffer(w / 2 + 9)))
                if k < ln.length / 100 * 6:
                    continue
                rr = D.rng_for("pole", ri)
                s = rr.choice((1, -1))
                prev = None
                for d, pnt, t in along(ln, 26.0, rr, phase=4.0):
                    n = np.array([-t[1], t[0]]) * s
                    q = pnt + n * (w / 2 + .45)
                    if not inside(q) or on_tar(q) or near_junction(q, 2):
                        prev = None
                        continue
                    items.append(D.item(f"DK_Pole{int(rr.random() * 2)}", q[0], q[1], .26 if side.contains(Point(*q)) else 0, n, ))
                    stat["pole"] += 1
                    if prev is not None and np.hypot(*(q - prev)) < 40:
                        for kz, zo in enumerate((-.7, -.25, .25, .7)):
                            a = np.array([prev[0], 8.02, prev[1]]) + np.array([t[0], 0, t[1]]) * zo
                            b = np.array([q[0], 8.02, q[1]]) + np.array([t[0], 0, t[1]]) * zo
                            cable(ov, a, b, rr.uniform(.35, .8))
                        cable(ov, np.array([prev[0], 5.6, prev[1]]), np.array([q[0], 5.6, q[1]]), rr.uniform(.5, 1.1), r=.025)
                        stat["cable"] += 5
                    prev = q
    return ov, items, stat


def cable(ov, a, b, sag, r=.012, n=10):
    t = np.linspace(0, 1, n + 1)
    P = a[None] + (b - a)[None] * t[:, None]
    P[:, 1] -= sag * 4 * t * (1 - t)
    d = b - a
    side = np.array([-d[2], 0, d[0]])
    side /= max(np.linalg.norm(side), 1e-9)
    for o in (side * r, np.array([0, r, 0])):                          # two crossed strips read as a round cable
        Q = np.empty((2 * len(P), 3))
        Q[0::2], Q[1::2] = P + o, P - o
        k = np.arange(len(P) - 1) * 2
        ov.tris("wire", Q, (24, 24, 24), np.concatenate([np.column_stack([k, k + 1, k + 2]), np.column_stack([k + 1, k + 3, k + 2])]))


class Cache:
    def __init__(self, W):
        self.W, self.d = W, {}
        self.respect = D.respect_zone(W)
        self._shops = None
        self._b = {}

    def __call__(self, c):
        if c["name"] not in self.d:
            self.d[c["name"]] = D.read_chunk(self.W, c)
        return self.d[c["name"]]

    def shops(self, c):
        if self._shops is None:
            plan = json.loads((D.ROOT / "build" / "city" / "plan.json").read_text())
            self._shops = {k: np.array([[u[1], u[2]] for u in v if "_shop" in u[0]]).reshape(-1, 2) for k, v in plan["chunks"].items()}
        return self._shops.get(c["name"], np.zeros((0, 2)))

    def built(self, c, q, r):
        if c["name"] not in self._b:
            import walls as WL
            B = WL.load(self.W.w, {c["name"]})
            ps = [b.poly for b in B.values() if b.poly is not None]
            self._b[c["name"]] = (shapely.STRtree(ps), ps)
        tree, ps = self._b[c["name"]]
        return any(ps[i].distance(Point(*q)) < r for i in tree.query(Point(*q).buffer(r + 1)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--area", default="")
    a = ap.parse_args()
    t0 = time.time()
    W = D.World()
    names = [n for n in a.only.split(",") if n]
    area = [float(x) for x in a.area.split(",")] if a.area else None
    todo = [c for c in W.chunks.values() if W.dressed(c) and (not names or c["name"] in names)
            and (area is None or (c["east"] < area[2] and c["east"] + 400 > area[0] and c["south"] < area[3] and c["south"] + 400 > area[1]))]
    cache = Cache(W)
    out_dir = D.OUT / "overlay"
    allitems, total, tris = [], Counter(), 0
    for i, c in enumerate(todo):
        ov, items, stat = chunk_dress(W, c, cache)
        if ov is not None:
            tris += ov.write(out_dir / f"{c['name']}_road.glb")
        allitems += items
        total.update(stat)
        if i % 25 == 0:
            print(f"[dress-roads] {i + 1}/{len(todo)} {c['name']} ({time.time() - t0:.0f}s)", flush=True)
    tag = "" if not (names or area) else "_part"
    (D.OUT / f"roads{tag}.json").write_text(json.dumps(dict(items=allitems, chunks=[c["name"] for c in todo], stats=dict(total)), separators=(",", ":")))
    print(f"[dress-roads] {len(todo)} chunks, overlay {tris:,} triangles, {len(allitems):,} instances, {time.time() - t0:.0f}s")
    print("[dress-roads]", dict(total))


if __name__ == "__main__":
    main()
