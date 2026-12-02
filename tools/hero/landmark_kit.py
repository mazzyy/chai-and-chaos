"""Shapes for landmarks: lofted prisms (tapering blades, towers), curved bands, domes, arches. Mesh space as kit.py
(x = east, y = up, z = south, metres). Every face gets its own outward normal and metre UVs."""
import math

import numpy as np

UP = np.array([0, 1.0, 0])
FLARE_POWER = [None]


def _q(m, mat, p, centre, col, a, uvs=None):
    p = [np.asarray(v, float) for v in p]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    if np.linalg.norm(n) < 1e-9:
        n = np.cross(p[2] - p[0], p[3] - p[0])
    n = n / (np.linalg.norm(n) + 1e-12)
    mid = sum(p) / 4
    if n @ (mid - centre) < 0:
        n = -n
    if uvs is None:
        e = p[1] - p[0]
        L = np.linalg.norm(e) or 1.0
        h = np.linalg.norm(p[3] - p[0])
        uvs = [(0, 0), (L, 0), (L, -h), (0, -h)]
    m.quad(mat, p, n, uvs, col, a, 0.0)


def loft(m, mat, sections, col, a=1.0, cap_top=True, cap_bottom=False, centre=None):
    """sections: list of rings (each a list of 3D points, same count, counter-clockwise seen from above)"""
    rings = [np.asarray(r, float) for r in sections]
    k = len(rings[0])
    for j in range(len(rings) - 1):
        A, B = rings[j], rings[j + 1]
        c = (A.mean(0) + B.mean(0)) / 2 if centre is None else centre
        acc = 0.0
        for i in range(k):
            i2 = (i + 1) % k
            L = float(np.linalg.norm(A[i2] - A[i]))
            h0, h1 = A[i][1], B[i][1]
            _q(m, mat, [A[i], A[i2], B[i2], B[i]], c, col, a, [(acc, -h0), (acc + L, -h0), (acc + L, -h1), (acc, -h1)])
            acc += L
    for ring, up in ((rings[-1], True), (rings[0], False)):
        if (up and cap_top) or (not up and cap_bottom):
            c = ring.mean(0)
            for i in range(k):
                t = [c, ring[i], ring[(i + 1) % k]]
                n = UP if up else -UP
                m.tri(mat, t, n, [(v[0], v[2]) for v in t], col, a, 0.0)


def rect_ring(c, d, w, t, y, yaw_dir):
    """rectangle w (along d) x t (across) centred at c (x, z) at height y; d = unit 2D direction"""
    d = np.asarray(d, float) / np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    c = np.asarray(c, float)
    pts = [c - d * w / 2 - n * t / 2, c + d * w / 2 - n * t / 2, c + d * w / 2 + n * t / 2, c - d * w / 2 + n * t / 2]
    return [np.array([p[0], y, p[1]]) for p in pts]


def blade(m, mat, base, d, w0, t0, w1, t1, h, tip, col, a=1.0, lean=(0.0, 0.0), steps=8, y0=0.0):
    """sword / sail blade: rectangle w0 x t0 at the foot tapering to w1 x t1 at height h, then a pointed tip of height tip
    (the point sits on the +d edge, like a sword cut on the slant). lean = (dx, dz) offset at the top."""
    secs = []
    for s in range(steps + 1):
        f = s / steps
        c = np.asarray(base, float) + np.asarray(lean) * f
        secs.append(rect_ring(c, d, w0 + (w1 - w0) * f, t0 + (t1 - t0) * f, y0 + h * f, d))
    d = np.asarray(d, float) / np.linalg.norm(d)
    ac = np.asarray(base, float) + np.asarray(lean) + d * w1 * .45
    apex = np.array([ac[0], y0 + h + tip, ac[1]])
    top = secs[-1]
    mid = sum(top) / 4
    secs.append([apex + (q - mid) * .04 for q in top])        # a near-point, slanted towards the +d edge
    loft(m, mat, secs, col, a, cap_top=True)
    return apex


def arc_band(m, mat, c, r_in, r_out, a0, a1, y0, y1, col, a=1.0, k=24):
    """curved wall segment (part of a ring) between angles a0..a1 (radians, in the x-z plane)"""
    c = np.asarray(c, float)
    P = lambda r, t, y: np.array([c[0] + r * math.cos(t), y, c[1] + r * math.sin(t)])
    cen = np.array([c[0], (y0 + y1) / 2, c[1]])
    for i in range(k):
        t0, t1 = a0 + (a1 - a0) * i / k, a0 + (a1 - a0) * (i + 1) / k
        _q(m, mat, [P(r_out, t0, y0), P(r_out, t1, y0), P(r_out, t1, y1), P(r_out, t0, y1)], cen, col, a)
        if r_in > 0:
            q = [P(r_in, t0, y0), P(r_in, t1, y0), P(r_in, t1, y1), P(r_in, t0, y1)]
            n = cen - (q[0] + q[1]) / 2
            m.quad(mat, q, np.array([n[0], 0, n[2]]) / (np.linalg.norm(n[[0, 2]]) + 1e-9), [(0, 0), (1, 0), (1, 1), (0, 1)], col, a, 0.0)
        top = [P(r_in, t0, y1), P(r_out, t0, y1), P(r_out, t1, y1), P(r_in, t1, y1)]
        m.quad(mat, top, UP, [(v[0], v[2]) for v in top], col, a, 0.0)


def disc(m, mat, c, r, y, col, a=1.0, k=40):
    c = np.asarray(c, float)
    for i in range(k):
        t0, t1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        t = [np.array([c[0], y, c[1]]), np.array([c[0] + r * math.cos(t1), y, c[1] + r * math.sin(t1)]), np.array([c[0] + r * math.cos(t0), y, c[1] + r * math.sin(t0)])]
        m.tri(mat, t, UP, [(v[0], v[2]) for v in t], col, a, 0.0)


def ring_kerb(m, c, r, y0, y1, k=72):
    """yellow / black painted round kerb (Karachi roundabouts)"""
    c = np.asarray(c, float)
    for i in range(k):
        t0, t1 = 2 * math.pi * i / k, 2 * math.pi * (i + 1) / k
        col = (0.79, 0.52, 0.05) if i % 2 else (0.02, 0.02, 0.02)
        p = [np.array([c[0] + r * math.cos(t0), y0, c[1] + r * math.sin(t0)]), np.array([c[0] + r * math.cos(t1), y0, c[1] + r * math.sin(t1)]),
             np.array([c[0] + r * math.cos(t1), y1, c[1] + r * math.sin(t1)]), np.array([c[0] + r * math.cos(t0), y1, c[1] + r * math.sin(t0)])]
        _q(m, "paint", p, np.array([c[0], (y0 + y1) / 2, c[1]]), col, .5)
        top = [np.array([c[0] + (r - .3) * math.cos(t0), y1, c[1] + (r - .3) * math.sin(t0)]), p[3], p[2], np.array([c[0] + (r - .3) * math.cos(t1), y1, c[1] + (r - .3) * math.sin(t1)])]
        m.quad("paint", top, UP, [(v[0], v[2]) for v in top], col, .5, 0.0)


def half_dome(m, mat, c, d, r, y0, col, a=1.0, k=16, inside=True):
    """quarter sphere (an apse) opening along -d: the glowing coffered vault inside the mall's arch"""
    c = np.asarray(c, float); d = np.asarray(d, float) / np.linalg.norm(d); n = np.array([-d[1], d[0]])
    P = lambda th, ph: np.array([c[0] + r * math.cos(ph) * (n[0] * math.cos(th) + d[0] * math.sin(th)), y0 + r * math.sin(ph),
                                 c[1] + r * math.cos(ph) * (n[1] * math.cos(th) + d[1] * math.sin(th))])
    cen = np.array([c[0], y0, c[1]])
    for i in range(k):
        for j in range(k // 2):
            th0, th1 = math.pi * i / k, math.pi * (i + 1) / k
            ph0, ph1 = (math.pi / 2) * j / (k // 2), (math.pi / 2) * (j + 1) / (k // 2)
            p = [P(th0, ph0), P(th1, ph0), P(th1, ph1), P(th0, ph1)]
            nn = cen - sum(p) / 4 if inside else sum(p) / 4 - cen
            nn /= np.linalg.norm(nn)
            shade = (.92 if (i + j) % 2 else 1.0)
            m.quad(mat, p, nn, [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)], tuple(x * shade for x in col), a, 0.0)


def extrude_profile(m, mat, shape, origin, u_dir, thick, col, a=1.0):
    """extrude a 2D profile (shapely Polygon in (u, y), may have holes such as arches) by thick metres; the profile plane
    contains u_dir (2D, horizontal) and the vertical. Faces: front, back, and all ring edges (outer outline + hole reveals)."""
    import mapbox_earcut as earcut
    from shapely.geometry.polygon import orient
    u_dir = np.asarray(u_dir, float) / np.linalg.norm(u_dir)
    w_dir = np.array([-u_dir[1], u_dir[0]])
    o = np.asarray(origin, float)
    P = lambda u, y, w: np.array([o[0] + u_dir[0] * u + w_dir[0] * w, y, o[1] + u_dir[1] * u + w_dir[1] * w])
    shape = orient(shape, 1.0)
    rings = [np.array(shape.exterior.coords[:-1])] + [np.array(r.coords[:-1]) for r in shape.interiors]
    V = np.concatenate(rings).astype(np.float32)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    tris = earcut.triangulate_float32(V, ends).reshape(-1, 3)
    nf = np.array([w_dir[0], 0, w_dir[1]])
    for w, n in ((thick / 2, nf), (-thick / 2, -nf)):
        for t in tris:
            m.tri(mat, [P(V[k][0], V[k][1], w) for k in t], n, [(V[k][0], -V[k][1]) for k in t], col, a, 0.0)
    cen = np.array([o[0], float(V[:, 1].mean()), o[1]])
    for ri, r in enumerate(rings):
        for i in range(len(r)):
            (u0, y0), (u1, y1) = r[i], r[(i + 1) % len(r)]
            q = [P(u0, y0, -thick / 2), P(u1, y1, -thick / 2), P(u1, y1, thick / 2), P(u0, y0, thick / 2)]
            e = np.array([u1 - u0, y1 - y0]); L = float(np.linalg.norm(e))
            if L < 1e-6:
                continue
            nn2 = np.array([e[1], -e[0]]) / L                    # outward in (u, y) for a CCW outer ring
            n3 = u_dir[0] * nn2[0], nn2[1], u_dir[1] * nn2[0]
            n3 = np.array([n3[0], n3[1], n3[2]])
            m.quad(mat, q, n3 / (np.linalg.norm(n3) + 1e-9), [(0, 0), (thick, 0), (thick, L), (0, L)], col, a, 0.0)


def flared(half_top, half_base, y_top, y_base=0.0, k=14, power=2.2):
    power = FLARE_POWER[0] if FLARE_POWER[0] else power
    """half-width along a concave flare from y_base (wide) to y_top (narrow): list of (u, y) on the +u side, bottom to top"""
    pts = []
    for i in range(k + 1):
        t = i / k
        y = y_base + (y_top - y_base) * t
        pts.append((half_top + (half_base - half_top) * (1 - t) ** power, y))
    return pts
