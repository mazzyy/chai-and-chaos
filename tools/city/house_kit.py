"""City houses for the ordinary map (DHA outside the 27th Street hero area, PECHS). Our own designs after the owner's
reference photos (docs/houses-plan.md), built on the Clifton villa kit (tools/hero/villa_kit.py: windows, gates from the
owner's gate images, hedges, bougainvillea, roof clutter) with the owner's door / gate models as fitted props.
Every house is a whole plot: compound wall, gates, forecourt, garden, house, roof clutter, pipes, grime.
Plot frame (villa_kit.PF): u along the street 0..W, v into the plot 0..D (v = 0 = street face of the front wall), y up.
Canonical mesh space: x = u, z = v, y = up (an instance only needs a rotation and a small stretch).
Types (TYPES): luxe, medit, cubist, dha80, warm, bahria, row, seventies, newbuild, pechs50, plus V1-V3 from villa_kit."""
import math
import random
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "hero"), str(ROOT / "tools" / "unreal")]
import kit as K  # noqa: E402
import villa_kit as VK  # noqa: E402
from kit import Frame, lin, tube  # noqa: E402
from villa_kit import PF, fill, openings, WALL_T  # noqa: E402
P0, PL, FH = VK.P0, VK.PL, VK.FH            # yard level, house plinth top, storey height
UP = np.array([0, 1.0, 0])
DARK = lin(34, 34, 36)
CAP = lin(206, 202, 194)


# ------------------------------------------------------------------ small helpers
def jit(c, rng, k=.05):
    f = 1 + rng.uniform(-k, k)
    return tuple(min(1.0, x * f) for x in c)


def auto_holes(L, y0, y1, rng, widths=(.9, 1.2, 1.5), every=3.4, p=.75):
    out = []
    n = max(0, int(L / every))
    for k in range(n):
        c = L * (k + .5) / n
        w = rng.choice(widths)
        if rng.random() < p and y1 - y0 > 2.6 and c - w / 2 > .3 and c + w / 2 < L - .3:
            out.append((c - w / 2, c + w / 2, y0 + 1.0, min(y0 + 2.3, y1 - .35), "win"))
    return out


def openings2(f, mat, col, a, u0, u1, v0, v1, holes, fr, rng, grille=False):
    """villa_kit.openings, plus 'tdoor' holes: reveals and a dark back only (the owner's door model goes in as a prop)"""
    f.wall(mat, u0, u1, v0, v1, [(h[0], h[1], h[2], h[3], 0) for h in holes], col, 0, a)
    for ha, hb, va, vb, kind in holes:
        if kind == "tdoor":
            f.rect("plaster", ha, hb, va, vb, -.26, lin(40, 36, 32), .6)
        else:
            fill(f, ha, hb, va, vb, kind, fr, rng, grille and kind != "door")


def walls4(m, pf, rng, box, y0, y1, mat, col, a, holes, fr, grille=False, skip=(), ac=.35):
    """four walls of box (u0, u1, v0, v1) from y0 to y1; holes: side -> list or 'auto'"""
    u0, u1, v0, v1 = box
    out = {}
    for side in ("front", "back", "left", "right"):
        if side in skip:
            continue
        f = pf.face(m, side, u0, u1, v0, v1)
        hs = holes.get(side, "auto")
        if hs == "auto":
            hs = auto_holes(f.L, y0, y1, rng)
        openings2(f, mat, col, a, 0, f.L, y0, y1, hs, fr, rng, grille)
        if side != "front" and hs and rng.random() < ac:
            K.ac_unit(f, rng, min(hs[0][1] + .75, f.L - .6), y0 + .45, 0)
        out[side] = (f, hs)
    return out


def slab(m, pf, u0, u1, v0, v1, y, t, mat, col, a=.8, soffit=None):
    pf.box(m, mat, u0, u1, v0, v1, y, y + t, col, a, bottom=soffit is None)
    if soffit:
        pf.flat(m, soffit[0], u0 + .01, u1 - .01, v0 + .01, v1 - .01, y - .002, soffit[1], .85, down=True)


def parapet(m, pf, box, y, h, mat, col, a, cap=CAP, capmat="concrete", sides=("front", "back", "left", "right"), glass_front=False):
    u0, u1, v0, v1 = box
    for i, side in enumerate(sides):
        f = pf.face(m, side, u0, u1, v0, v1)
        e = i * .003
        if glass_front and side == "front":
            f.box(mat, 0, f.L, y, y + .25, -.2, 0, col, a, back=True)
            f.box("glass", 0, f.L, y + .25, y + 1.1, -.11, -.09, (1, 1, 1), 1)
            f.box("metal", 0, f.L, y + 1.06, y + 1.11, -.14, -.06, DARK, .8)
            continue
        f.box(mat, 0, f.L, y, y + h + e, -.2, 0, col, a, back=True)
        f.box(capmat, -.05, f.L + .05, y + h + e, y + h + .06 + e, -.25, .05, cap, a)


def glass_rail(f, u0, u1, y, w, h=1.05):
    f.box("glass", u0, u1, y, y + h - .05, w - .012, w + .012, (1, 1, 1), 1)
    f.box("metal", u0, u1, y + h - .05, y + h, w - .03, w + .03, DARK, .8)


def iron_rail(f, u0, u1, y, w, h, col, a=.7, step=.12):
    u = u0 + .04
    while u < u1 - .02:
        f.box("metal", u - .01, u + .01, y, y + h, w - .01, w + .01, col, a)
        u += step
    for vv in (y + .06, y + h - .04):
        f.box("metal", u0, u1, vv - .02, vv + .02, w - .02, w + .02, col, a)


def balusters(f, u0, u1, y, w, h, col, a):
    """turned-look balusters (two stacked boxes) with a thick rail and plinth"""
    f.box("concrete", u0, u1, y, y + .12, w - .1, w + .1, col, a)
    f.box("concrete", u0, u1, y + h - .1, y + h, w - .12, w + .12, col, a)
    u = u0 + .15
    while u < u1 - .1:
        f.box("concrete", u - .045, u + .045, y + .12, y + h * .45, w - .045, w + .045, col, a)
        f.box("concrete", u - .03, u + .03, y + h * .45, y + h - .1, w - .03, w + .03, col, a)
        u += .24


def frame_box(f, ha, hb, va, vb, col, depth=.32, t=.2, a=.8, mat="concrete"):
    """deep frame round an opening (the Bahria / new-build look)"""
    f.box(mat, ha - t, ha, va - t, vb + t, 0, depth, col, a)
    f.box(mat, hb, hb + t, va - t, vb + t, 0, depth, col, a)
    f.box(mat, ha, hb, vb, vb + t, 0, depth, col, a)
    f.box(mat, ha, hb, va - t, va, 0, depth, col, a)


def leds(m, pf, pts, y):
    for u, v in pts:
        pf.flat(m, "glow", u - .06, u + .06, v - .06, v + .06, y - .004, lin(255, 244, 220), 1, down=True)


def tri_band(f, u0, u1, y, size, col, a=.8, gap=.12):
    """row of triangles in relief (1980s DHA motif), point down"""
    u = u0
    while u + size <= u1:
        p = [f.P(u, y, .05), f.P(u + size, y, .05), f.P(u + size / 2, y - size * .8, .05)]
        f.m.tri("plaster", p, f.n, [(0, 0), (1, 0), (.5, 1)], col, a, f.seed)
        for i in range(3):
            q0, q1 = p[i], p[(i + 1) % 3]
            b0, b1 = q0 - f.n * .05, q1 - f.n * .05
            e = q1 - q0
            nn = np.cross(e, f.n)
            nn = nn / max(np.linalg.norm(nn), 1e-9)
            c_ = (p[0] + p[1] + p[2]) / 3
            if nn @ ((q0 + q1) / 2 - c_) < 0:
                nn = -nn
            f.m.quad("plaster", [b0, b1, q1, q0], nn, [(0, 0), (1, 0), (1, .1), (0, .1)], col, a, f.seed)
        u += size + gap


def pent(f, u0, u1, y, depth, col, a=.7, mat="htile"):
    """small sloping tile canopy over a window / gate (y = wall top of the canopy)"""
    p = [f.P(u0, y, 0), f.P(u1, y, 0), f.P(u1, y - depth * .55, depth), f.P(u0, y - depth * .55, depth)]
    nrm = np.cross(p[1] - p[0], p[3] - p[0])
    nrm = nrm / np.linalg.norm(nrm)
    if nrm[1] < 0:
        nrm = -nrm
    f.m.quad(mat, p, nrm, [(u0, 0), (u1, 0), (u1, depth), (u0, depth)], col, a, f.seed)
    f.m.quad("concrete", p[::-1], -nrm, [(0, 0)] * 4, lin(150, 140, 126), a, f.seed)
    for u in (u0, u1):
        f.m.tri("concrete", [f.P(u, y, 0), f.P(u, y - depth * .55, depth), f.P(u, y - depth * .55, 0)], f.d, [(0, 0), (1, 0), (1, 1)], lin(170, 160, 146), a, f.seed)


def hip_roof(m, pf, box, y, pitch=.5, over=.6, col=lin(255, 255, 255), fascia=lin(236, 230, 218), a=.75):
    """hipped clay-tile roof over box with eaves; returns the ridge height"""
    u0, u1, v0, v1 = box
    a0, b0, c0, d0 = u0 - over, u1 + over, v0 - over, v1 + over
    W, D = b0 - a0, d0 - c0
    h = min(W, D) / 2 * pitch
    P = lambda u, v, yy: pf.P(u, v, yy)
    if W >= D:
        r0, r1 = (a0 + D / 2, (c0 + d0) / 2), (b0 - D / 2, (c0 + d0) / 2)
        planes = [((a0, c0), (b0, c0), r1, r0), ((b0, d0), (a0, d0), r0, r1)]
        tris = [((a0, d0), (a0, c0), r0), ((b0, c0), (b0, d0), r1)]
    else:
        r0, r1 = ((a0 + b0) / 2, c0 + W / 2), ((a0 + b0) / 2, d0 - W / 2)
        planes = [((b0, c0), (b0, d0), r1, r0), ((a0, d0), (a0, c0), r0, r1)]
        tris = [((a0, c0), (b0, c0), r0), ((b0, d0), (a0, d0), r1)]
    def put(pts, ys):
        Q = [P(p[0], p[1], yy) for p, yy in zip(pts, ys)]
        nn = np.cross(Q[1] - Q[0], Q[-1] - Q[0])
        nn = nn / max(np.linalg.norm(nn), 1e-9)
        if nn[1] < 0:
            nn = -nn
        e = np.array([Q[1][0] - Q[0][0], 0, Q[1][2] - Q[0][2]])
        e = e / max(np.linalg.norm(e), 1e-9)
        uv = [(float(q @ e), float(-(q[1] - y) * 1.9)) for q in Q]            # u along the eave, v down the slope
        (m.quad if len(Q) == 4 else m.tri)("htile", Q, nn, uv, col, a, pf.seed)
    for pl in planes:
        put(pl, (y, y, y + h, y + h))
    for t in tris:
        put(t, (y, y, y + h))
    # fascia band and soffit
    for side in ("front", "back", "left", "right"):
        f = pf.face(m, side, a0, b0, c0, d0)
        f.box("concrete", 0, f.L, y - .2, y + .02, -.12, 0, fascia, a)
    pf.flat(m, "concrete", a0, b0, c0, d0, y - .2, lin(220, 214, 204), a, down=True)
    return y + h


def drainpipes(m, pf, rng, box, ytop, sides=("front", "left", "right", "back")):
    u0, u1, v0, v1 = box
    pc = lin(*rng.choice(((150, 150, 146), (200, 198, 190), (60, 60, 60))))
    for side in sides:
        if rng.random() < .6:
            f = pf.face(m, side, u0, u1, v0, v1)
            uu = .25 if rng.random() < .5 else f.L - .25
            f.rod("plastic", (uu, ytop + .5, .3), (uu, ytop + .5, .07), .045, pc, .6)
            f.rod("plastic", (uu, ytop + .5, .07), (uu, P0 + .2, .07), .045, pc, .6)
            K.decal(f, rng, rng.randint(0, 12), uu, P0 + .1, .9, rng.uniform(1.2, 2.2), a=.8)


def grime(m, pf, rng, box, ytop, k=1.0, sides=("front", "left", "right")):
    u0, u1, v0, v1 = box
    for side in sides:
        f = pf.face(m, side, u0, u1, v0, v1)
        for _ in range(int(rng.randint(0, 2) * k + (1 if k > 1.2 else 0))):
            K.decal(f, rng, rng.randint(0, 12), rng.uniform(.8, max(.9, f.L - .8)), ytop - rng.uniform(1.0, 2.4), rng.uniform(.8, 1.6), rng.uniform(1.2, 2.4))
        if k > 1.2 and rng.random() < .6:                       # damp at the foot of old walls
            K.decal(f, rng, rng.choice(K.PATCH), rng.uniform(1, max(1.1, f.L - 1)), P0, rng.uniform(1.2, 2.4), rng.uniform(.5, .9), a=.8)


def shrubs(m, rng, pf, u0, u1, v0, v1, h, n, mat="conoc", col=lin(200, 210, 190)):
    for _ in range(n):
        cu, cv = rng.uniform(u0, u1), rng.uniform(v0, v1)
        r = rng.uniform(.35, .6)
        c = pf.P(cu, cv, P0 + h * .5)
        smp = lambda: pf.P(cu + rng.uniform(-r, r), cv + rng.uniform(-r, r), P0 + rng.uniform(.15, h))
        VK.cards(m, rng, smp, c, int(18 + 30 * r), .5, mat, col)


# ------------------------------------------------------------------ compound (boundary wall + gates)
def compound(m, pf, rng, W, D, spec, att):
    """spec: h, mat, col, a, cap, gates [(u0, u1, kind, h)], piers mat/col, lamps, top ('none'|'grille'|'glass'|'fence'|'rail'),
    solid (height of the solid part when top == 'rail'), sides (build side and back walls)"""
    h, mat, col, a = spec["h"], spec["mat"], spec["col"], spec.get("a", .75)
    solid = spec.get("solid", h)
    gates = sorted(spec["gates"])
    runs, x = [], 0.0
    for g0, g1, *_ in gates:
        if g0 - .25 > x:
            runs.append((x, g0 - .25))
        x = max(x, g1 + .25)
    if x < W:
        runs.append((x, W))
    for u0, u1 in runs:
        pf.box(m, mat, u0, u1, 0, WALL_T, 0, solid, col, a, sides="front back")
        pf.box(m, spec.get("capmat", "concrete"), u0 - .02, u1 + .02, -.04, WALL_T + .04, solid, solid + .07, spec.get("cap", CAP), a * .9)
        f = pf.face(m, "front", u0, u1, 0, WALL_T)
        f.box(mat, 0, f.L, -.05, .32, 0, .035, tuple(c * .78 for c in col), a * .55)                        # damp plinth band
        if spec.get("grimy") and f.L > 1:
            for _ in range(max(1, int(f.L / 4))):
                K.decal(f, rng, rng.randint(0, 12), rng.uniform(.5, f.L - .5), solid - rng.uniform(.6, 1.4), rng.uniform(.6, 1.4), rng.uniform(.6, 1.3))
        top = spec.get("top", "none")
        y = solid + .07
        if top == "grille":
            iron_rail(f, 0, f.L, y, -WALL_T / 2, .6, DARK)
        elif top == "glass":
            f.box("glass", .05, f.L - .05, y, y + .55, -.13, -.11, (1, 1, 1), 1)
            f.box("metal", 0, f.L, y + .52, y + .57, -.15, -.09, DARK, .8)
        elif top == "fence":                                                        # white board fence on top
            u = .02
            while u < f.L - .05:
                f.box("paint", u, u + .14, y, y + .75, -.14, -.1, lin(240, 240, 236), .8)
                u += .17
        elif top == "rail":                                                         # iron railing panels between piers
            iron_rail(f, 0, f.L, y, -WALL_T / 2, h - y, spec.get("rail_col", DARK), .7, .14)
    piers = spec.get("piers")
    if piers:
        pm, pc, ph = piers
        pts = sorted({round(g0 - .5, 3) for g0, *_ in gates} | {round(g1, 3) for _, g1, *_ in gates} | {0.0, round(W - .5, 3)})
        if spec.get("pier_every"):
            pts = sorted(set(pts) | {round(u, 3) for u in np.arange(spec["pier_every"], W - 1, spec["pier_every"])})
        for u in pts:
            pf.box(m, pm, u, u + .5, -.1, WALL_T + .1, 0, ph, pc, a)
            pf.box(m, "concrete", u - .05, u + .55, -.15, WALL_T + .15, ph, ph + .1, spec.get("cap", CAP), a * .9)
            if spec.get("lamps") and any(abs(u - g) < .6 or abs(u - g1) < .1 for g, g1, *_ in gates):
                uc = u + .25
                pf.box(m, "metal", uc - .12, uc + .12, .05 - .12, .05 + .12, ph + .1, ph + .15, DARK, .8)
                pf.box(m, "glow", uc - .09, uc + .09, .05 - .09, .05 + .09, ph + .15, ph + .45, lin(250, 236, 200), 1)
                pf.box(m, "metal", uc - .12, uc + .12, .05 - .12, .05 + .12, ph + .45, ph + .5, DARK, .8)
    for g0, g1, kind, gh in gates:
        if kind.startswith("P:") or kind.startswith("C:"):
            att.append(dict(asset=kind, u=(g0 + g1) / 2, v=WALL_T / 2, y=0.0, face="front", w=g1 - g0, h=gh))
        elif kind in ("woodv", "panel", "white", "orange", "slat_h"):
            gate2(m, pf, kind, g0, g1, gh, rng)
        else:
            VK.gate(m, pf, kind, g0, g1, gh, rng)
    # meter box and gas riser on the street face, plaque by the small gate
    if runs:
        r0 = max(runs, key=lambda r: r[1] - r[0])
        f = pf.face(m, "front", 0, W, 0, WALL_T)
        if r0[1] - r0[0] > 1.6:
            mu = rng.uniform(r0[0] + .3, r0[1] - 1.0)
            f.box("metal", mu, mu + .5, 1.0, 1.6, 0, .18, lin(170, 172, 168), .45)
            f.box("metal", mu + .05, mu + .45, 1.3, 1.45, .18, .185, lin(30, 34, 36), .6)
            f.rod("metal", (mu + .25, 1.0, .09), (mu + .25, P0 - .1, .09), .022, lin(60, 60, 60), .5)
            gu = mu + .75
            f.rod("metal", (gu, P0, .07), (gu, .95, .07), .028, lin(220, 180, 40), .5)
        small = min(gates, key=lambda g: g[1] - g[0])
        pu = small[1] + .35 if small[1] + .8 < W else small[0] - .55
        f.box("metal", pu - .17, pu + .17, 1.55, 1.78, .1, .12, lin(*rng.choice(((190, 160, 80), (230, 228, 220), (40, 40, 40)))), .8)
    if spec.get("sides", True):
        sc = lin(206, 200, 188)
        for u in (0.0, W - WALL_T):
            pf.box(m, "plasterold", u, u + WALL_T, WALL_T, D, 0, h + .05, sc, .6, sides="left right back")
        pf.box(m, "plasterold", 0, W, D - WALL_T, D, 0, h + .05, sc, .6, sides="front back")


def gate2(m, pf, kind, u0, u1, h, rng):
    """extra gate leaves: woodv (vertical wood slats, tall modern), panel (grey steel panels, 1980s), white (white steel with
    bars), orange (painted steel with a sun-burst bar pattern, new small houses), slat_h (horizontal wood slats)"""
    v = WALL_T / 2
    for f in (pf.face(m, "front", u0, u1, v - .03, v + .03), pf.face(m, "back", u0, u1, v - .03, v + .03)):
        L = f.L
        fc = DARK if kind in ("woodv", "slat_h", "panel") else (lin(236, 236, 230) if kind == "white" else lin(200, 96, 30))
        for a0, a1, b0, b1 in ((0, L, P0 + .02, P0 + .1), (0, L, h - .08, h), (0, .07, P0, h), (L - .07, L, P0, h)):
            f.box("metal", a0, a1, b0, b1, 0, .035, fc, .8)
        if kind == "woodv":
            wc = lin(*rng.choice(((150, 104, 64), (124, 84, 52), (168, 122, 80))))
            u = .09
            while u < L - .1:
                f.box("cwood", u, min(u + .13, L - .07), P0 + .1, h - .08, 0, .03, wc, .85)
                u += .15
        elif kind == "slat_h":
            wc = lin(*rng.choice(((150, 104, 64), (124, 84, 52))))
            y = P0 + .12
            while y < h - .12:
                f.box("cwood", .07, L - .07, y, y + .12, 0, .03, wc, .85)
                y += .145
        elif kind == "panel":
            pc = lin(*rng.choice(((70, 74, 78), (84, 88, 92), (58, 62, 66))))
            f.box("metal", .07, L - .07, P0 + .1, h - .08, 0, .02, pc, .55)
            k = max(2, int(L / 1.1))
            for i in range(k):
                ua = .12 + i * (L - .24) / k
                f.box("metal", ua + .04, ua + (L - .24) / k - .04, P0 + .3, h - .3, .02, .035, tuple(c * 1.12 for c in pc), .55)
        else:                                                    # white / orange: bars + solid lower half + top pattern
            gc = fc
            f.box("metal", .07, L - .07, P0 + .1, P0 + 1.0, 0, .02, gc, .6)
            u = .14
            while u < L - .1:
                f.box("metal", u - .012, u + .012, P0 + 1.0, h - .08, .005, .025, gc, .6)
                u += .13
            for k in range(max(1, int(L / 1.2))):
                cu = (k + .5) * L / max(1, int(L / 1.2))
                for j in range(7):
                    t = math.pi * j / 6
                    f.rod("metal", (cu, P0 + 1.0, .03), (cu + .45 * math.cos(t), P0 + 1.0 + .45 * math.sin(t), .03), .012, gc, .6)
        if L > 2.4:
            f.box("metal", L / 2 - .02, L / 2 + .02, P0, h, 0, .04, fc, .8)


# ------------------------------------------------------------------ house types
def luxe(m, pf, rng, W, D, att):
    """after ref 1: big cantilevered slabs with wood soffits, full glass, stone column, glass balconies, tall wood gate"""
    wall = jit(lin(250, 250, 248), rng, .02)
    gw = min(6.0, W * .3)
    gu = W - gw - 1.0 if rng.random() < .5 else 1.0
    pu = gu - 1.6 if gu > W / 2 else gu + gw + .6
    compound(m, pf, rng, W, D, dict(h=2.7, mat="cwhite", col=wall, a=.85, gates=[(gu, gu + gw, "woodv", 2.65), (pu, pu + 1.1, "woodv", 2.4)],
                                     top="none", cap=lin(236, 236, 232)), att)
    for uu0, uu1 in ((.5, min(gu, pu) - .3), (max(gu + gw, pu + 1.1) + .3, W - .5)):        # planter strip outside the wall
        if uu1 - uu0 > 1:
            pf.box(m, "cslab", uu0, uu1, -.75, -.05, 0, .45, lin(230, 226, 216), .8, sides="front left right")
            shrubs(m, rng, pf, uu0 + .2, uu1 - .2, -.6, -.2, .9, int((uu1 - uu0) / .8), "conoc")
    pf.flat(m, "slabs", WALL_T, W - WALL_T, WALL_T, D - WALL_T, P0, lin(206, 204, 198), .8)
    hu0, hu1, hv0, hv1 = 1.6, W - 1.6, 6.5, min(D - 2.5, 6.5 + max(12, W * .9))
    F1, F2, F3 = PL + FH + .3, PL + 2 * FH + .6, PL + 3 * FH + .6
    fr = DARK
    # ground floor: glass sliding wall behind a deep porch
    walls4(m, pf, rng, (hu0, hu1, hv0, hv1), PL, F1, "cwhite", wall, .85,
           {"front": [(.6, (hu1 - hu0) * .45, PL + .1, F1 - .35, "glass"), ((hu1 - hu0) * .55, (hu1 - hu0) * .55 + 1.3, PL, PL + 2.6, "door")]}, fr)
    pf.box(m, "concrete", hu0 - .2, hu1 + .2, hv0 - 2.2, hv1 + .2, P0 - .05, PL, lin(214, 210, 202), .8)        # plinth + front terrace
    for s_ in range(3):
        pf.box(m, "concrete", hu0 + (hu1 - hu0) * .5, hu0 + (hu1 - hu0) * .5 + 2.2, hv0 - 2.2 - (s_ + 1) * .3, hv0 - 2.2 - s_ * .3, P0 - .05, PL - (s_ + 1) * .2, lin(220, 216, 208), .8)
    # first floor: pushed out 2.4 m over half the front
    cu = hu0 + (hu1 - hu0) * .5
    slab(m, pf, hu0 - .1, hu1 + .1, hv0 - 2.4, hv1 + .1, F1 - .3, .3, "cwhite", wall, .85, soffit=("cwood", lin(255, 255, 255)))
    walls4(m, pf, rng, (hu0, cu, hv0 - 2.4, hv1), F1, F2, "cwhite", wall, .85,
           {"front": [(.3, cu - hu0 - .3, F1 + .15, F2 - .4, "glass")], "right": []}, fr)
    walls4(m, pf, rng, (cu, hu1, hv0, hv1), F1, F2, "cwhite", wall, .85,
           {"front": [(.4, hu1 - cu - .4, F1 + .1, F2 - .45, "glass")], "left": []}, fr)
    f = pf.face(m, "front", cu, hu1, hv0, hv1)
    glass_rail(f, .1, f.L - .1, F1, 2.2)                                                            # balcony on the slab
    leds(m, pf, [(u, hv0 - 1.2) for u in np.arange(hu0 + .8, hu1, 1.6)], F1 - .3)
    # stone column at the joint, full height
    pf.box(m, "cslab", cu - .35, cu + .35, hv0 - 2.75, hv0 - 2.05, PL, F3 + .4, lin(236, 230, 220), .85)
    # roof slabs: thin dark fascia, wood soffit, big overhang
    slab(m, pf, hu0 - 1.2, hu1 + 1.0, hv0 - 3.6, hv1 + .6, F2 - .05, .38, "cgrey", lin(80, 80, 82), .85, soffit=("cwood", lin(255, 255, 255)))
    leds(m, pf, [(u, hv0 - 3.0) for u in np.arange(hu0, hu1, 1.8)], F2 - .05)
    # top floor: a smaller glass room + its own floating slab, stair glazing
    t0, t1 = hu0 + (hu1 - hu0) * .35, hu1 - .4
    walls4(m, pf, rng, (t0, t1, hv0 + 1.5, hv0 + 7.5), F2 + .33, F3, "cwhite", wall, .85,
           {"front": [(.3, (t1 - t0) - .3, F2 + .45, F3 - .3, "glass")]}, fr)
    slab(m, pf, t0 - 1.4, t1 + .8, hv0 - .2, hv0 + 8.2, F3, .34, "cgrey", lin(80, 80, 82), .85, soffit=("cwood", lin(255, 255, 255)))
    parapet(m, pf, (hu0 - 1.2, hu1 + 1.0, hv0 - 3.6, hv1 + .6), F2 + .33, .25, "cwhite", wall, .85, glass_front=True)
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2 + .33, lin(190, 184, 172), .5)
    VK.roof_stuff(m, pf, rng, hu0 + 1, t0 - .5, hv0 + 6, hv1 - .3, F2 + .33)
    drainpipes(m, pf, rng, (hu0, hu1, hv0, hv1), F2, ("left", "right", "back"))
    # garden: palms and a hedge by the wall, car in the porch
    att.append(dict(asset="P:SM_Palm", u=hu0 - 1.0 if hu0 > 2 else hu1 + .8, v=hv0 - 1.5, y=P0, face="front", size=rng.uniform(6.5, 8.5)))
    VK.hedge(m, pf, WALL_T + .1, min(gu, pu) - .3, WALL_T + .05, 2.9, rng, flower=.3)
    att.append(dict(asset="V:VH_Sedan" + str(rng.randint(0, 1)), u=gu + gw / 2, v=hv0 - 4.6, y=P0, face="front", along=True))
    return dict(foot=(hu0, hu1, hv0, hv1), top=F3 + .34)


def medit(m, pf, rng, W, D, att):
    """after ref 2: Mediterranean villa, clay-tile hip roofs, arched loggia, balustrades, stone piers with lamps"""
    wall = jit(lin(*rng.choice(((244, 222, 186), (240, 216, 180), (246, 230, 200)))), rng, .02)
    trim = lin(250, 244, 232)
    gw = min(5.0, W * .32)
    gu = 1.2 if rng.random() < .5 else W - gw - 1.2
    pu = gu + gw + 1.0 if gu < W / 2 else gu - 2.1
    compound(m, pf, rng, W, D, dict(h=2.4, mat="cwhite2", col=wall, a=.75, solid=1.0, top="rail", gates=[(gu, gu + gw, "arched", 2.35), (pu, pu + 1.1, "bars", 2.2)],
                                     piers=("hstack", (1, 1, 1), 2.55), lamps=True, pier_every=3.2, cap=trim), att)
    pf.flat(m, "cslab", WALL_T, W - WALL_T, WALL_T, 6.5, P0, lin(236, 228, 214), .8)
    pf.flat(m, "lawn", WALL_T + .2, W - WALL_T - .2, 6.5, D - WALL_T, P0 - .004, lin(110, 124, 64), .8)
    shrubs(m, rng, pf, WALL_T + .4, gu - .4 if gu > 2 else W - 1.5, WALL_T + .5, WALL_T + 1.3, 1.2, 6, "bougain", lin(255, 255, 255))
    hu0, hu1, hv0, hv1 = 1.4, W - 1.4, 6.0, min(D - 2.5, 6.0 + max(11, W * .8))
    F1, F2 = PL + FH, PL + 2 * FH
    fr = lin(70, 52, 40)
    wu = hu0 + (hu1 - hu0) * .42                          # main block | wing with the loggia
    left_wing = rng.random() < .5
    mb = (wu, hu1, hv0, hv1) if left_wing else (hu0, hu1 - (wu - hu0), hv0, hv1)
    wb = (hu0, wu, hv0 + 1.8, hv1) if left_wing else (hu1 - (wu - hu0), hu1, hv0 + 1.8, hv1)
    pf.box(m, "concrete", hu0 - .15, hu1 + .15, hv0 - .15, hv1 + .15, P0 - .05, PL, lin(214, 206, 192), .8)
    # main block: two storeys, arched door, surrounds and hoods
    L = mb[1] - mb[0]
    hs1 = [(L / 2 - .7, L / 2 + .7, PL, PL + 2.7, "door")] + [(c - .65, c + .65, PL + .9, PL + 2.5, "win") for c in (L * .18, L * .82) if L > 6]
    hs2 = [(c - .65, c + .65, F1 + .5, F1 + 2.5, "win") for c in (L * .18, L / 2, L * .82)]
    w = walls4(m, pf, rng, mb, PL, F1, "cwhite2", wall, .75, {"front": hs1}, fr, False)
    w2 = walls4(m, pf, rng, mb, F1, F2, "cwhite2", wall, .75, {"front": hs2}, fr, False)
    f = w["front"][0]
    for ha, hb, va, vb, kind in hs1 + hs2:
        frame_box(f, ha, hb, va, vb, trim, .08, .14, .8)
        if kind == "win":
            f.box("concrete", ha - .3, hb + .3, vb + .14, vb + .28, 0, .35, trim, .8)
    f.box("concrete", 0, f.L, F1 - .14, F1 + .1, 0, .12, trim, .8)
    bu0, bu1 = L / 2 - 1.6, L / 2 + 1.6                                                    # balcony over the door
    f.box("concrete", bu0, bu1, F1 - .2, F1 + .05, 0, 1.2, trim, .8)
    balusters(Frame(m, f.P(bu0, 0, 1.15)[[0, 2]], f.P(bu1, 0, 1.15)[[0, 2]], f.n[[0, 2]], f.seed), 0, bu1 - bu0, F1 + .05, 0, .95, trim, .8)
    for cu_ in (bu0 + .1, bu1 - .35):
        f.box("concrete", cu_, cu_ + .25, PL, F1 - .2, .85, 1.1, trim, .8)
    # wing: arched loggia on the ground floor, terrace with balustrade above
    Lw = wb[1] - wb[0]
    n_ar = max(2, int(Lw / 2.2))
    arch = [(Lw * (k + .5) / n_ar - .8, Lw * (k + .5) / n_ar + .8, PL, PL + 2.6, 1) for k in range(n_ar)]
    fw = pf.face(m, "front", *wb)
    fw.wall("cwhite2", 0, Lw, PL, F1, arch, wall, 0, .75)
    fw.rect("plaster", .1, Lw - .1, PL, F1 - .2, -2.0, lin(214, 200, 180), .7)                # back wall of the loggia
    pf.flat(m, "cslab", wb[0], wb[1], wb[2] - .0, wb[2] + 2.0, PL + .005, lin(236, 228, 214), .8)
    for side in ("left", "right", "back"):
        g = pf.face(m, side, *wb)
        openings(g, "cwhite2", wall, .75, 0, g.L, PL, F1, auto_holes(g.L, PL, F1, rng), fr, rng)
    slab(m, pf, wb[0], wb[1], wb[2], wb[3], F1 - .12, .2, "concrete", trim, .8)
    balusters(pf.face(m, "front", *wb), 0, Lw, F1 + .08, -.12, .9, trim, .8)
    # roofs
    top = hip_roof(m, pf, mb, F2, .48, .65, fascia=trim)
    t1 = mb[0] + .8 if not left_wing else mb[1] - 4.8
    walls4(m, pf, rng, (t1, t1 + 4.0, hv0 + 3.0, hv0 + 7.0), top - .4, top + 2.6, "cwhite2", wall, .75, {}, fr)          # tower room
    hip_roof(m, pf, (t1, t1 + 4.0, hv0 + 3.0, hv0 + 7.0), top + 2.6, .6, .5, fascia=trim)
    grime(m, pf, rng, mb, F2, .25)
    drainpipes(m, pf, rng, mb, F2 - .2, ("left", "right", "back"))
    for pu_ in (WALL_T + .9, W - WALL_T - .9):
        att.append(dict(asset="P:SM_Palm", u=pu_, v=rng.uniform(3, 5.5), y=P0, face="front", size=rng.uniform(5.5, 8)))
    return dict(foot=(hu0, hu1, hv0, hv1), top=top + 4)


def cubist(m, pf, rng, W, D, att):
    """after ref 3: interlocking white boxes, travertine and dark-grey panel cladding, ribbon windows, white board fence, pool"""
    wall = jit(lin(248, 248, 246), rng, .02)
    gw = min(5.2, W * .33)
    gu = W - gw - .9 if rng.random() < .5 else .9
    pu = gu - 1.5 if gu > W / 2 else gu + gw + .5
    compound(m, pf, rng, W, D, dict(h=2.6, mat="cwhite", col=wall, a=.85, solid=1.9, top="fence", gates=[(gu, gu + gw, "laser", 2.5), (pu, pu + 1.0, "laser", 2.4)],
                                     cap=lin(240, 240, 236)), att)
    pf.flat(m, "slabs", WALL_T, W - WALL_T, WALL_T, 7.0, P0, lin(196, 194, 190), .8)
    pf.flat(m, "lawn", WALL_T, W - WALL_T, 7.0, D - WALL_T, P0 - .004, lin(96, 128, 58), .85)
    hu0, hu1, hv0, hv1 = 1.4, W - 1.4, 7.0, min(D - 6.5 if W >= 18 else D - 2.5, 7.0 + max(11, W * .75))
    F1, F2 = PL + FH, PL + 2 * FH
    fr = DARK
    a_ = (hu0, hu0 + (hu1 - hu0) * .58, hv0, hv1)                                        # white main box
    b_ = (hu0 + (hu1 - hu0) * .58, hu1, hv0 - 1.0, hv1 - 2)                               # grey-clad box, pushed forward
    pf.box(m, "concrete", hu0 - .1, hu1 + .1, hv0 - 1.1, hv1 + .1, P0 - .05, PL, lin(214, 212, 206), .8)
    La, Lb = a_[1] - a_[0], b_[1] - b_[0]
    walls4(m, pf, rng, a_, PL, F1, "cslab", lin(255, 255, 255), .85, {"front": [(.5, La - 2.2, PL + .1, F1 - .4, "glass"), (La - 1.7, La - .5, PL, PL + 2.5, "door")]}, fr)
    walls4(m, pf, rng, a_, F1, F2, "cwhite", wall, .85, {"front": [(1.0, La - 1.0, F1 + .9, F1 + 2.3, "glass")]}, fr)
    walls4(m, pf, rng, b_, PL, F1, "cwhite", wall, .85, {"front": [(.5, Lb - .5, PL + .1, F1 - .5, "glass")], "left": []}, fr)
    w = walls4(m, pf, rng, b_, F1, F2, "metal", lin(78, 80, 84), .8, {"front": [(.4, Lb - .4, F1 + .3, F2 - .5, "glass")], "left": []}, fr)
    fb = w["front"][0]
    u = 0.0
    while u < Lb:                                                                          # vertical panel joints
        fb.box("metal", u, u + .03, F1, F2, 0, .015, lin(50, 52, 56), .8)
        u += .9
    pf.box(m, "cwhite", b_[0] - .15, b_[1] + .15, b_[2] - .35, b_[3] + .15, F2, F2 + .35, wall, .85)              # frame round the grey box
    pf.box(m, "cwhite", b_[1], b_[1] + .3, b_[2] - .35, b_[3] + .15, PL, F2, wall, .85, sides="front right back")
    for bx in (a_, b_):
        pf.flat(m, "roof", bx[0], bx[1], bx[2], bx[3], F2 + (.36 if bx is b_ else 0), lin(190, 184, 172), .5)
    parapet(m, pf, a_, F2, .9, "cwhite", wall, .85, cap=lin(240, 240, 236), glass_front=True)
    walls4(m, pf, rng, (a_[0] + .6, a_[0] + 4.2, hv1 - 4.2, hv1 - .6), F2, F2 + 2.8, "cwhite", wall, .85, {"front": [(.4, 2.2, F2 + .2, F2 + 2.5, "glass")]}, fr)
    slab(m, pf, a_[0] + .4, a_[0] + 4.4, hv1 - 4.4, hv1 - .4, F2 + 2.8, .2, "cwhite", wall, .85)
    VK.roof_stuff(m, pf, rng, a_[0] + 4.6, a_[1] - .5, hv0 + .5, hv0 + 6, F2)
    if W >= 18 and D - hv1 > 6:                                                            # pool behind the house
        p0, p1, q0, q1 = hu0 + 1, hu0 + 9, hv1 + 1.2, hv1 + 4.8
        pf.box(m, "cslab", p0 - .4, p1 + .4, q0 - .4, q1 + .4, P0, P0 + .12, lin(236, 230, 220), .8)
        pf.flat(m, "glass", p0, p1, q0, q1, P0 + .1, lin(40, 150, 170), 1)
        pf.flat(m, "paint", p0, p1, q0, q1, P0 - .3, lin(70, 170, 190), 1)
        pf.box(m, "cslab", p1 + 1, p1 + 1.6, q0, q0 + .6, P0, P0 + 3.2, lin(236, 230, 220), .8)                  # sculpture frame
        pf.box(m, "cslab", p1 + 1, p1 + 1.6, q1 - .6, q1, P0, P0 + 3.2, lin(236, 230, 220), .8)
        pf.box(m, "cslab", p1 + 1, p1 + 1.6, q0, q1, P0 + 3.2, P0 + 3.7, lin(236, 230, 220), .8)
    shrubs(m, rng, pf, WALL_T + .3, W - WALL_T - .3, WALL_T + .3, WALL_T + .9, 1.3, int(W / 1.6), "conoc")
    drainpipes(m, pf, rng, a_, F2, ("left", "back"))
    return dict(foot=(hu0, hu1, hv0 - 1, hv1), top=F2 + 3.0)


def dha80(m, pf, rng, W, D, att):
    """after ref 4: 1980s DHA house, rough white stucco, triangle motifs, small square windows, grey panel garage gate under a
    tiled canopy, red-brick drive, palm and shrubs"""
    wall = jit(lin(*rng.choice(((244, 244, 240), (238, 236, 228), (236, 238, 236)))), rng, .02)
    motif = lin(70, 74, 80)
    gw = min(5.0, W * .4)
    gu = W - gw - .5 if rng.random() < .5 else .5
    pu = gu - 1.5 if gu > W / 2 else gu + gw + .45
    compound(m, pf, rng, W, D, dict(h=2.3, mat="cwhite", col=wall, a=.6, gates=[(gu, gu + gw, "panel", 2.3), (pu, pu + 1.0, "panel", 2.2)], grimy=True), att)
    f = pf.face(m, "front", gu - .25, gu + gw + .25, 0, WALL_T)                                     # tiled canopy over the garage gate
    pf.box(m, "cwhite", gu - .25, gu + gw + .25, 0, WALL_T, 2.35, 2.75, wall, .6, sides="front back")
    pent(f, 0, f.L, 3.05, .75, lin(110, 112, 116), .6)
    pf.flat(m, "hbrick", gu - .2, gu + gw + .2, -2.4, WALL_T, P0 - .1, (1, 1, 1), .8)                # brick drive into the street
    pf.flat(m, "hbrick", WALL_T, W - WALL_T, WALL_T, 5.0, P0, (1, 1, 1), .75)
    pf.flat(m, "dust", WALL_T, W - WALL_T, 5.0, D - WALL_T, P0 - .004, lin(196, 178, 146), .7)
    hu0, hu1, hv0, hv1 = 1.0, W - 1.0, 4.8, min(D - 2.0, 4.8 + max(10, W * .9))
    F1, F2 = PL + FH, PL + 2 * FH
    fr = lin(46, 46, 48)
    pf.box(m, "concrete", hu0 - .1, hu1 + .1, hv0 - .1, hv1 + .1, P0 - .05, PL, lin(206, 200, 190), .6)
    L = hu1 - hu0
    du = L * .2 if gu > W / 2 else L * .7
    hs1 = [(du, du + 1.1, PL, PL + 2.3, "door"), (L * .45, L * .45 + 1.2, PL + 1.0, PL + 2.2, "win")]
    w1 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), PL, F1, "cwhite", wall, .6, {"front": hs1}, fr, grille=True)
    sb = (hu0 + L * .3, hu1, hv0 - 1.2, hv1)                                                         # first floor stepped forward
    L2 = sb[1] - sb[0]
    hs2 = [(L2 * .55, L2 * .55 + 1.2, F1 + .9, F1 + 2.1, "win"), (L2 * .15, L2 * .15 + .6, F1 + 1.2, F1 + 1.8, "win")]
    w2 = walls4(m, pf, rng, sb, F1, F2, "cwhite", wall, .6, {"front": hs2}, fr, grille=False)
    slab(m, pf, sb[0], sb[1], sb[2], hv0, F1 - .2, .2, "cwhite", wall, .6)
    f2 = w2["front"][0]
    tri_band(f2, L2 * .5, L2 * .5 + 2.0, F1 + .75, .28, motif)                                       # motifs under the window
    tri_band(f2, L2 * .1, L2 * .1 + 1.4, F2 - .05, .26, motif)
    frame_box(f2, L2 * .15, L2 * .15 + .6, F1 + 1.2, F1 + 1.8, motif, .06, .1, .7, "plaster")
    f1 = w1["front"][0]
    tri_band(f1, L * .45 - .1, L * .45 + 1.4, PL + .85, .22, motif)
    f1.box("concrete", du - .4, du + 1.5, PL + 2.45, PL + 2.6, 0, .8, wall, .6)                        # flat hood over the door
    parapet(m, pf, sb, F2, .7, "cwhite", wall, .6)
    parapet(m, pf, (hu0, sb[0], hv0, hv1), F1, .9, "cwhite", wall, .6, sides=("front", "left", "back"))
    pf.flat(m, "roof", hu0, sb[0], hv0, hv1, F1, lin(188, 182, 170), .45)
    pf.flat(m, "roof", sb[0], sb[1], sb[2], sb[3], F2, lin(188, 182, 170), .45)
    VK.roof_stuff(m, pf, rng, sb[0] + .3, sb[1] - .3, hv0, hv1, F2)
    grime(m, pf, rng, (hu0, hu1, hv0, hv1), F1, 1.6)
    grime(m, pf, rng, sb, F2, 1.6)
    drainpipes(m, pf, rng, sb, F2, ("front", "left", "back"))
    att.append(dict(asset="P:SM_Palm", u=W - 1.8 if gu < W / 2 else 1.8, v=2.8, y=P0, face="front", size=rng.uniform(4.5, 6.5)))
    shrubs(m, rng, pf, WALL_T + .3, W - WALL_T - .3, WALL_T + .3, WALL_T + 1.0, 1.4, int(W / 2.2), "conoc")
    if rng.random() < .6:
        att.append(dict(asset="V:VH_Hatch" + str(rng.randint(0, 3)), u=gu + gw / 2, v=2.6, y=P0, face="front", along=False))
    return dict(foot=(hu0, hu1, hv0 - 1.2, hv1), top=F2 + 3)


def warm(m, pf, rng, W, D, att):
    """after ref 5: warm beige modern, double-height portico, ledgestone column + panel, tall wood door, roof pergola"""
    wall = jit(lin(*rng.choice(((232, 210, 172), (226, 204, 170), (236, 218, 186)))), rng, .02)
    gw = min(5.0, W * .38)
    gu = .6 if rng.random() < .5 else W - gw - .6
    pu = gu + gw + .5 if gu < W / 2 else gu - 1.6
    compound(m, pf, rng, W, D, dict(h=2.4, mat="cwhite2", col=wall, a=.8, gates=[(gu, gu + gw, "slats", 2.35), (pu, pu + 1.1, "slats", 2.25)],
                                     piers=("hstack", (1, 1, 1), 2.5), cap=lin(222, 206, 178)), att)
    pf.flat(m, "slabs", WALL_T, W - WALL_T, WALL_T, D - WALL_T, P0, lin(214, 206, 192), .8)
    hu0, hu1, hv0, hv1 = 1.2, W - 1.2, 5.5, min(D - 2.2, 5.5 + max(10, W * .85))
    F1, F2 = PL + FH, PL + 2 * FH
    fr = lin(40, 36, 32)
    L = hu1 - hu0
    pf.box(m, "concrete", hu0 - .1, hu1 + .1, hv0 - 1.6, hv1 + .1, P0 - .05, PL, lin(214, 206, 192), .8)
    po = (L * .08, L * .08 + 3.0) if gu > W / 2 else (L - 3.0 - L * .08, L - L * .08)                    # portico span
    hs1 = [(po[0] + .7, po[1] - .7, PL, PL + 3.0, "door"), ((L * .55, L * .55 + 2.2) if gu > W / 2 else (L * .15, L * .15 + 2.2)) + (PL + .3, F1 - .3, "glass")]
    walls4(m, pf, rng, (hu0, hu1, hv0, hv1), PL, F1, "cwhite2", wall, .8, {"front": hs1}, fr)
    hs2 = [((L * .5, L * .5 + 2.6) if gu > W / 2 else (L * .1, L * .1 + 2.6)) + (F1 + .5, F2 - .4, "glass")]
    w2 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), F1, F2, "cwhite2", wall, .8, {"front": hs2}, fr)
    f = w2["front"][0]
    f.box("hstack", po[0] - .9, po[0] - .2, PL, F2 + .3, 0, .12, (1, 1, 1), .85)                             # stone strip
    # double-height portico frame
    f.box("cwhite2", po[0] - .2, po[0] + .25, PL, F2 + .4, 0, 1.6, wall, .8)
    f.box("cwhite2", po[1] - .25, po[1] + .2, PL, F2 + .4, 0, 1.6, wall, .8)
    f.box("cwhite2", po[0] - .2, po[1] + .2, F2 - .1, F2 + .4, 0, 1.6, wall, .8, bottom=True)
    f.box("hstack", po[1] - .25, po[1] + .2, PL, F2 - .1, 1.6, 1.62, (1, 1, 1), .85)
    leds(m, pf, [(hu0 + (po[0] + po[1]) / 2, hv0 - .8)], F2 - .1)
    f.box("cwhite2", 0, L, F1 - .12, F1 + .1, 0, .7, wall, .8)                                                  # thin cantilever band
    slab(m, pf, hu0 - .3, hu1 + .3, hv0 - .3, hv1 + .3, F2, .3, "cwhite2", wall, .8)
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2 + .3, lin(190, 184, 172), .5)
    parapet(m, pf, (hu0 - .3, hu1 + .3, hv0 - .3, hv1 + .3), F2 + .3, .35, "cwhite2", wall, .8, glass_front=True)
    # pergola over the roof terrace
    gu0, gu1, gv0, gv1 = hu0 + L * .45, hu1 - .3, hv0 + .2, hv0 + 4.8
    for uu, vv in ((gu0, gv0), (gu1, gv0), (gu0, gv1), (gu1, gv1)):
        pf.box(m, "cwhite2", uu - .12, uu + .12, vv - .12, vv + .12, F2 + .3, F2 + 3.0, wall, .8)
    for vv in (gv0, gv1):
        pf.box(m, "cwood", gu0 - .2, gu1 + .2, vv - .08, vv + .08, F2 + 2.82, F2 + 3.05, lin(255, 255, 255), .8)
    for uu in np.arange(gu0, gu1 + .01, .32):
        pf.box(m, "cwood", uu - .04, uu + .04, gv0 - .3, gv1 + .3, F2 + 3.05, F2 + 3.2, lin(255, 255, 255), .8)
    walls4(m, pf, rng, (hu0 + .5, hu0 + 3.5, hv1 - 4, hv1 - .5), F2 + .3, F2 + 2.9, "cwhite2", wall, .8, {}, fr)       # stair room
    slab(m, pf, hu0 + .3, hu0 + 3.7, hv1 - 4.2, hv1 - .3, F2 + 2.9, .15, "cwhite2", wall, .8)
    for k in range(2):
        c = pf.P(hu0 + 1.2 + k * 1.1, hv1 - 2.2, F2 + 3.05)
        tube(m, "metal", c, c + UP * 1.1, .42, .42, lin(30, 30, 32), .7, pf.seed, 12)
    drainpipes(m, pf, rng, (hu0, hu1, hv0, hv1), F2, ("left", "right", "back"))
    att.append(dict(asset="C:cl-planter", u=hu0 + po[1] + .6, v=hv0 - 1.0, y=PL, face="front"))
    shrubs(m, rng, pf, WALL_T + .3, W - WALL_T - .3, WALL_T + .3, WALL_T + .8, 1.0, int(W / 2), "conoc")
    return dict(foot=(hu0, hu1, hv0, hv1), top=F2 + 3.3)


def bahria(m, pf, rng, W, D, att):
    """after ref 6: small two-storey box (120-240 sq yd), ledgestone panel, deep window frame, corner balcony, low wall, wood gate"""
    wall = jit(lin(*rng.choice(((236, 228, 214), (242, 238, 230), (226, 216, 198)))), rng, .02)
    gw = min(3.6, W * .38)
    gu = W - gw - .3 if rng.random() < .5 else .3
    compound(m, pf, rng, W, D, dict(h=1.3, mat="cwhite2", col=wall, a=.8, gates=[(gu, gu + gw, "slat_h", 1.55)],
                                     piers=("hstack", (1, 1, 1), 1.75), cap=lin(220, 212, 198)), att)
    pf.flat(m, "slabs", gu, gu + gw, WALL_T, 3.6, P0, lin(206, 200, 190), .8)
    pf.flat(m, "dust", WALL_T, W - WALL_T, WALL_T, D - WALL_T, P0 - .004, lin(176, 150, 112), .7)
    hu0, hu1, hv0, hv1 = .4, W - .4, 3.4, D - 1.8
    F1, F2 = PL + FH, PL + 2 * FH
    fr = lin(40, 40, 40)
    L = hu1 - hu0
    pf.box(m, "concrete", hu0 - .1, hu1 + .1, hv0 - .1, hv1 + .1, P0 - .05, PL, lin(206, 200, 190), .7)
    pr = (L - 3.2, L) if gu > W / 2 else (0, 3.2)                                                         # porch recess at the gate side
    st = (0, L - 3.2) if gu > W / 2 else (3.2, L)
    w = walls4(m, pf, rng, (hu0 + st[0], hu0 + st[1], hv0, hv1), PL, F1, "cwhite2", wall, .8,
               {"front": [((st[1] - st[0]) * .5 - 1.0, (st[1] - st[0]) * .5 + 1.0, PL + .5, F1 - .5, "glass")]}, fr)
    w["front"][0].box("hstack", 0, st[1] - st[0], PL, F1 - .05, 0, .06, (1, 1, 1), .85)
    pf.face(m, "front", hu0 + pr[0], hu0 + pr[1], hv0 + 2.0, hv1).wall("cwhite2", 0, 3.2, PL, F1, [(1.0, 2.2, PL, PL + 2.3, 0)], wall, 0, .8)
    att.append(dict(asset="P:SM_DoorWood", u=hu0 + pr[0] + 1.6, v=hv0 + 2.0 + .2, y=PL, face="front", w=1.2, h=2.3))
    for side in ("left", "right", "back"):
        g = pf.face(m, side, hu0, hu1, hv0, hv1)
        openings(g, "cwhite2", wall, .8, 0, g.L, PL, F1, auto_holes(g.L, PL, F1, rng, (.9, 1.2), 3.6, .5), fr, rng)
    w2 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), F1, F2, "cwhite2", wall, .8,
                {"front": [(st[0] + (st[1] - st[0]) * .5 - 1.1, st[0] + (st[1] - st[0]) * .5 + 1.1, F1 + .4, F2 - .5, "glass"),
                           (pr[0] + .6, pr[1] - .6, F1, F1 + 2.4, "door")]}, fr)
    f2 = w2["front"][0]
    c_ = st[0] + (st[1] - st[0]) * .5
    frame_box(f2, c_ - 1.1, c_ + 1.1, F1 + .4, F2 - .5, wall, .38, .22, .8, "cwhite2")
    f2.box("concrete", pr[0], pr[1], F1 - .18, F1 + .05, 0, 1.0, wall, .8)                                 # balcony over the porch
    iron_rail(Frame(m, f2.P(pr[0], 0, 1.0)[[0, 2]], f2.P(pr[1], 0, 1.0)[[0, 2]], f2.n[[0, 2]], f2.seed), 0, pr[1] - pr[0], F1 + .05, 0, 1.0, DARK, .7, .1)
    f2.box("hstack", (pr[0] if gu > W / 2 else pr[1]) - .25, (pr[0] if gu > W / 2 else pr[1]) + .25, PL, F2, .0, .4, (1, 1, 1), .85)
    f2.box("cwhite2", 0, L, F1 - .14, F1 + .06, 0, .25, wall, .8)
    parapet(m, pf, (hu0, hu1, hv0, hv1), F2, .9, "cwhite2", wall, .8)
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2, lin(188, 182, 170), .5)
    for k in range(rng.randint(1, 2)):
        c = pf.P(hu0 + 1 + k * 1.2, hv1 - 1.2, F2)
        tube(m, "metal", c, c + UP * 1.2, .48, .48, lin(*rng.choice(((30, 30, 32), (44, 86, 150)))), .7, pf.seed, 12)
    shrubs(m, rng, pf, WALL_T + .3, W - WALL_T - .3, WALL_T + .3, 2.4, 1.0, 3, "conoc")
    drainpipes(m, pf, rng, (hu0, hu1, hv0, hv1), F2, ("left", "right"))
    return dict(foot=(hu0, hu1, hv0, hv1), top=F2 + 1.4)


def row(m, pf, rng, W, D, att):
    """after ref 7: terraced Bahria-style villa, carport under the first floor, deep eave bands, low wall, brick drive.
    No side walls (the neighbours touch)."""
    wall = jit(lin(*rng.choice(((234, 216, 184), (228, 208, 176), (238, 224, 196)))), rng, .015)
    trim = tuple(c * 1.04 for c in wall)
    cp = (W - 3.4, W) if rng.random() < .5 else (0, 3.4)
    compound(m, pf, rng, W, D, dict(h=1.1, mat="cwhite2", col=wall, a=.8, gates=[(cp[0] + .2, cp[1] - .2, "slat_h", .01)], sides=False, cap=trim), att)
    pf.flat(m, "hbrick", cp[0], cp[1], -2.4, 5.5, P0, (1, 1, 1), .8)
    pf.flat(m, "lawn", WALL_T, W - WALL_T, WALL_T, 3.4, P0 - .004, lin(104, 122, 60), .8)
    hu0, hu1, hv0, hv1 = 0, W, 3.4, D - 1.5
    F1, F2 = PL * .4 + FH, PL * .4 + 2 * FH
    fr = lin(236, 236, 232)
    L = W
    rest = (3.4, L) if cp[0] == 0 else (0, L - 3.4)
    pf.box(m, "concrete", hu0, hu1, hv0, hv1, P0 - .05, PL * .4, lin(206, 200, 190), .7)
    w = walls4(m, pf, rng, (rest[0], rest[1], hv0, hv1), PL * .4, F1, "cwhite2", wall, .8,
               {"front": [(1.0, 2.8, PL * .4 + .6, F1 - .5, "glass"), (rest[1] - rest[0] - 1.9, rest[1] - rest[0] - .8, PL * .4, PL * .4 + 2.3, "door")],
                "left": [], "right": []}, fr, ac=0)
    pf.face(m, "front", cp[0], cp[1], hv0 + 5.0, hv1).rect("cwhite2", 0, 3.4, PL * .4, F1, 0, wall, .75)                  # carport back wall
    pf.face(m, "front", cp[0], cp[1], hv0 + 5.0, hv1).rect("wood", 1.2, 2.2, PL * .4, PL * .4 + 2.1, .02, lin(110, 80, 56), .7)
    w2 = walls4(m, pf, rng, (0, W, hv0, hv1), F1, F2, "cwhite2", wall, .8,
                {"front": [(.8, 2.4, F1 + .6, F2 - .6, "win"), (W - 2.6, W - 1.0, F1 + .6, F2 - .6, "win")], "left": [], "right": []}, fr, ac=0)
    slab(m, pf, cp[0], cp[1], hv0, hv0 + 5.0, F1 - .25, .25, "cwhite2", wall, .8)
    leds(m, pf, [((cp[0] + cp[1]) / 2, hv0 + 2.5)], F1 - .25)
    f2 = w2["front"][0]
    for y in (F1 - .2, F2):                                                                              # deep eave bands
        f2.box("cwhite2", -.2 if cp[0] == 0 else 0, L + (0 if cp[0] == 0 else .2), y, y + .28, 0, .75, trim, .8, bottom=True)
    pf.flat(m, "roof", 0, W, hv0, hv1, F2, lin(188, 182, 170), .5)
    parapet(m, pf, (0, W, hv0, hv1), F2, .5, "cwhite2", wall, .8, sides=("front", "back"))
    for k in range(rng.randint(1, 2)):
        c = pf.P(1.2 + k * 1.1, hv1 - 1.4, F2)
        tube(m, "metal", c, c + UP * 1.1, .45, .45, lin(*rng.choice(((30, 30, 32), (210, 206, 196)))), .7, pf.seed, 12)
    cu_ = cp[1] - .35 if cp[0] == 0 else cp[0]                                                       # carport column at the front corner
    pf.box(m, "cwhite2", cu_, cu_ + .35, hv0, hv0 + .35, P0, F1 - .25, wall, .8)
    wu0, wu1 = (cp[1], cp[1] + .25) if cp[0] == 0 else (cp[0] - .25, cp[0])
    pf.box(m, "cwhite2", wu0, wu1, 0, hv0, 0, 1.1, wall, .8)
    pf.box(m, "concrete", wu0 - .03, wu1 + .03, -.03, hv0, 1.1, 1.16, trim, .8)
    for y0 in (F1,):                                                                                  # deep frames round the upper windows
        for ha, hb in ((.8, 2.4), (W - 2.6, W - 1.0)):
            frame_box(f2, ha, hb, F1 + .6, F2 - .6, trim, .3, .16, .8, "cwhite2")
    f2.box("metal", 2.6, 3.4, F1 + 1.3, F1 + 1.5, 0, .04, DARK, .6)
    f = pf.face(m, "front", 0, W, 0, WALL_T)
    f.box("metal", (rest[0] + rest[1]) / 2 - .2, (rest[0] + rest[1]) / 2 + .2, .7, .95, .1, .12, lin(236, 232, 222), .8)   # house number
    if rng.random() < .55:
        att.append(dict(asset="V:VH_Sedan" + str(rng.randint(0, 1)), u=(cp[0] + cp[1]) / 2, v=hv0 + 2.4, y=P0, face="front", along=False))
    if rng.random() < .4:
        att.append(dict(asset="P:SM_Palm", u=(rest[0] + rest[1]) / 2, v=1.6, y=P0, face="front", size=rng.uniform(4, 5.5)))
    return dict(foot=(0, W, hv0, hv1), top=F2 + 1.2)


def seventies(m, pf, rng, W, D, att):
    """after ref 8: 1970s Karachi house: round tower bay, clay-tile window canopies, brick-faced gate piers, white steel
    gates, carport canopy, paved courtyard, rose planters, blank name panel"""
    wall = jit(lin(*rng.choice(((232, 206, 160), (226, 196, 150), (236, 214, 176), (222, 206, 184)))), rng, .03)
    band = lin(*rng.choice(((110, 78, 58), (90, 70, 56), (120, 96, 70))))
    gw = min(4.3, W * .36)
    gu = W - gw - .6 if rng.random() < .5 else .6
    pu = gu - 1.5 if gu > W / 2 else gu + gw + .45
    use_trellis = rng.random() < .5
    compound(m, pf, rng, W, D, dict(h=2.3, mat="ccream", col=wall, a=.6, gates=[(gu, gu + gw, "P:SM_Gate" if use_trellis else "white", 2.3), (pu, pu + 1.0, "white", 2.2)],
                                     piers=("hbrick", (1, 1, 1), 2.45) if not use_trellis else None, grimy=True, cap=lin(214, 200, 176)), att)
    pf.flat(m, "slabs", WALL_T, W - WALL_T, WALL_T, D - WALL_T, P0, lin(196, 190, 180), .75)
    hu0, hu1, hv0, hv1 = .9, W - .9, 4.6, min(D - 1.8, 4.6 + max(10, W))
    F1, F2 = PL + FH, PL + 2 * FH
    fr = lin(*rng.choice(((60, 44, 34), (230, 228, 220), (40, 64, 56))))
    L = hu1 - hu0
    pf.box(m, "concrete", hu0 - .1, hu1 + .1, hv0 - .1, hv1 + .1, P0 - .05, PL, lin(206, 198, 184), .6)
    tu = L - 1.9 if gu < W / 2 else 1.9                                                                 # tower bay centre on the far side from the gate
    hs1 = [(L * .45, L * .45 + 1.1, PL, PL + 2.3, "tdoor")] if gu < W / 2 else [(L * .42, L * .42 + 1.1, PL, PL + 2.3, "tdoor")]
    w1 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), PL, F1, "ccream", wall, .6, {"front": [h for h in hs1]}, fr, grille=True)
    w2 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), F1, F2, "ccream", wall, .6,
                {"front": [(L * .35, L * .35 + 1.4, F1 + .9, F1 + 2.2, "win")] if L > 8 else []}, fr, grille=True)
    for f, y in ((w1["front"][0], PL), (w2["front"][0], F1)):
        for ha, hb, va, vb, kind in (w1 if y == PL else w2)["front"][1]:
            if kind == "win":
                pent(f, ha - .35, hb + .35, vb + .55, .6, (1, 1, 1), .65)
        f.box("concrete", 0, f.L, y + FH - .12, y + FH + .1, 0, .1, band, .6)
    f1 = w1["front"][0]
    pent(f1, L * .45 - .5 if gu < W / 2 else L * .42 - .5, (L * .45 if gu < W / 2 else L * .42) + 1.6, PL + 2.95, .8, (1, 1, 1), .65)
    att.append(dict(asset="P:SM_DoorCarved" if rng.random() < .5 else "P:SM_DoorWood", u=hu0 + (L * .45 if gu < W / 2 else L * .42) + .55, v=hv0 + .2, y=PL, face="front", w=1.1, h=2.3))
    # round tower bay (half cylinder out of the front wall)
    r = 1.7
    cu, cv = hu0 + tu, hv0
    segs = 10
    for k in range(segs):
        t0, t1 = math.pi * k / segs, math.pi * (k + 1) / segs
        p0, p1 = (cu - r * math.cos(t0), cv - r * math.sin(t0)), (cu - r * math.cos(t1), cv - r * math.sin(t1))
        nrm = np.array([-math.cos((t0 + t1) / 2), -math.sin((t0 + t1) / 2)])
        a_ = pf.xz(*p0); b_ = pf.xz(*p1); n_ = pf.t * nrm[0] + pf.n * nrm[1]
        g = Frame(m, a_, b_, n_, pf.seed)
        win = 3 <= k <= 6
        for y0 in (PL, F1):
            if win:
                g.rect("ccream", 0, g.L, y0, y0 + .95, 0, wall, .6)
                g.rect("ccream", 0, g.L, y0 + 2.2, y0 + FH, 0, wall, .6)
                g.rect("glass", 0, g.L, y0 + .95, y0 + 2.2, -.12, (1, 1, 1), 1)
                for u in np.linspace(.05, g.L - .05, 3):
                    g.box("metal", u - .01, u + .01, y0 + .95, y0 + 2.2, -.04, -.02, lin(40, 40, 40), .7)
                for vv in (y0 + 1.3, y0 + 1.8):
                    g.box("metal", 0, g.L, vv - .01, vv + .01, -.05, -.02, lin(40, 40, 40), .7)
            else:
                g.rect("ccream", 0, g.L, y0, y0 + FH, 0, wall, .6)
            g.box("concrete", 0, g.L, y0 + FH - .14, y0 + FH + .08, 0, .12, band, .6)
        g.rect("ccream", 0, g.L, F2, F2 + 1.0, 0, wall, .6)
        g.box("concrete", -.02, g.L + .02, F2 + 1.0, F2 + 1.08, -.05, .1, band, .6)
        g.box("concrete", -.02, g.L + .02, PL - .5, PL, 0, .06, lin(200, 190, 174), .6)
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2, lin(186, 178, 164), .45)
    parapet(m, pf, (hu0, hu1, hv0, hv1), F2, 1.0, "ccream", wall, .6, cap=band)
    VK.roof_stuff(m, pf, rng, hu0 + .4, hu1 - .4, hv0 + 1, hv1, F2)
    # carport canopy over the drive
    c0, c1 = gu + .1, gu + gw - .1
    for uu in (c0, c1):
        for vv in (WALL_T + .6, hv0 - .5):
            tube(m, "metal", pf.P(uu, vv, P0), pf.P(uu, vv, P0 + 2.6), .05, .05, lin(40, 46, 44), .6, pf.seed, 6)
    for k in range(12):
        ua, ub = c0 - .2 + (c1 - c0 + .4) * k / 12, c0 - .2 + (c1 - c0 + .4) * (k + 1) / 12
        um = (ua + ub) / 2
        for p0_, p1_, dy in ((ua, um, .04), (um, ub, -.04)):
            Q = [pf.P(p0_, WALL_T + .3, P0 + 2.75), pf.P(p1_, WALL_T + .3, P0 + 2.75 + dy), pf.P(p1_, hv0 - .2, P0 + 2.45 + dy), pf.P(p0_, hv0 - .2, P0 + 2.45)]
            m.quad("metal", Q, UP, [(q[0], q[2]) for q in Q], lin(150, 60, 44), .55, pf.seed)
    pf.box(m, "plasterold", 1.0 if gu > W / 2 else W - 4.0, (4.0 if gu > W / 2 else W - 1.0), WALL_T + .3, WALL_T + 1.0, P0, P0 + .5, lin(200, 196, 188), .6)    # planter
    shrubs(m, rng, pf, 1.2 if gu > W / 2 else W - 3.8, (3.8 if gu > W / 2 else W - 1.2), WALL_T + .4, WALL_T + .9, 1.3, 5, "bougain", lin(255, 255, 255))
    grime(m, pf, rng, (hu0, hu1, hv0, hv1), F2, 1.8)
    drainpipes(m, pf, rng, (hu0, hu1, hv0, hv1), F2)
    f = pf.face(m, "front", 0, W, 0, WALL_T)
    nu = (pu + .5) if gu > W / 2 else (W - 1.6)
    f.box("paint", nu - .5, nu + .5, 1.5, 1.85, .02, .04, lin(236, 232, 220), .8)                         # blank name panel
    if rng.random() < .5:
        att.append(dict(asset="V:VH_Hatch" + str(rng.randint(0, 3)), u=gu + gw / 2, v=3.0, y=P0, face="front", along=False))
    return dict(foot=(hu0, hu1, hv0 - r, hv1), top=F2 + 3)


def newbuild(m, pf, rng, W, D, att):
    """after ref 9: new small house (120-240 sq yd): white with dark-grey border bands, wood-strip panel, glass roof rail,
    frame canopy, LED downlights, open stair in the porch, orange steel gate, patterned tile forecourt"""
    wall = jit(lin(*rng.choice(((244, 244, 242), (236, 236, 234), (240, 238, 232)))), rng, .015)
    bandc = lin(*rng.choice(((52, 54, 58), (70, 70, 72), (40, 42, 46))))
    gk = rng.choice(("orange", "orange", "white"))
    hu0, hu1, hv0, hv1 = .2, W - .2, 3.0, D - 1.2
    F1, F2 = PL + FH, PL + 2 * FH
    L = hu1 - hu0
    st = (L - 2.6, L - .3) if rng.random() < .5 else (.3, 2.6)                                      # open stair bay
    compound(m, pf, rng, W, D, dict(h=1.4, mat="cwhite2", col=wall, a=.8, gates=[(hu0 + st[0], hu0 + st[1], gk, 2.1), (1.2 if st[0] > 1 else W - 3.4, (3.4 if st[0] > 1 else W - 1.2), gk, 2.1)],
                                     piers=("cwhite2", bandc, 2.25), cap=bandc), att)
    pf.flat(m, "hfloor", WALL_T, W - WALL_T, WALL_T, hv0 + .2, PL - .05, (1, 1, 1), .85)
    pf.box(m, "concrete", WALL_T, W - WALL_T, WALL_T, hv0, P0 - .05, PL - .06, lin(200, 198, 192), .8, sides="front")
    for s_ in range(3):
        pf.box(m, "concrete", W * .4, W * .4 + 2.0, WALL_T - (s_ + 1) * .32 + .02, WALL_T - s_ * .32, P0 - .05, PL - .06 - (s_ + 1) * .18, lin(206, 204, 198), .8)
    fr = DARK
    body = (hu0 + (st[1] if st[0] < 1 else 0), hu0 + (st[0] if st[0] > 1 else L), hv0, hv1)
    Lb = body[1] - body[0]
    w1 = walls4(m, pf, rng, body, PL, F1, "cwhite2", wall, .8, {"front": [(Lb * .15, Lb * .15 + 1.6, PL + .9, PL + 2.3, "win"), (Lb * .62, Lb * .62 + 1.1, PL, PL + 2.4, "door")]}, fr, grille=True)
    w2 = walls4(m, pf, rng, (hu0, hu1, hv0, hv1), F1, F2, "cwhite2", wall, .8, {"front": [(L * .3, L * .7, F1 + .1, F1 + 2.5, "glass")]}, fr)
    f2 = w2["front"][0]
    frame_box(f2, .02, L - .02, F1 - .1, F2 + .9, bandc, .45, .35, .85, "paint")                     # dark border band round the whole front
    f2.box("cwood", (L - .9) if st[0] < 1 else .2, (L - .2) if st[0] < 1 else .9, PL, F2 + .6, .2, .26, lin(255, 255, 255), .85)
    glass_rail(f2, L * .3, L * .7, F1 + .02, .55)
    f2.box("concrete", L * .28, L * .72, F1 - .15, F1 + .02, 0, .65, wall, .8)
    leds(m, pf, [(hu0 + u, hv0 - .2) for u in np.arange(.6, L, 1.0)], F1 - .15)
    # open stair in the porch bay, up the side wall
    sa, sb = hu0 + st[0], hu0 + st[1]
    for k in range(17):
        y0 = PL + k * (FH / 17)
        vv = hv0 + .2 + k * .26
        pf.box(m, "concrete", sa + .1, sb - .1, vv, vv + .28, y0, y0 + FH / 17, lin(214, 212, 206), .8)
    for k in range(0, 17, 2):
        p_ = pf.P(sa + .15, hv0 + .3 + k * .26, PL + k * FH / 17)
        tube(m, "metal", p_, p_ + UP * .95, .015, .015, lin(200, 200, 200), .8, pf.seed, 4)
    tube(m, "metal", pf.P(sa + .15, hv0 + .3, PL + .95), pf.P(sa + .15, hv0 + .3 + 16 * .26, PL + 16 * FH / 17 + .95), .02, .02, lin(220, 220, 220), .8, pf.seed, 4)
    pf.face(m, "front", sa, sb, hv0 + 4.6, hv1).rect("cwhite2", 0, sb - sa, PL, F1, 0, wall, .8)
    slab(m, pf, sa, sb, hv0, hv0 + 4.6, F1 - .2, .2, "cwhite2", wall, .8)
    # roof: frame canopy over part of the terrace, glass rail
    pf.flat(m, "roof", hu0, hu1, hv0, hv1, F2, lin(190, 184, 172), .5)
    parapet(m, pf, (hu0, hu1, hv0, hv1), F2, .25, "paint", bandc, .85, cap=bandc, glass_front=True)
    c0 = (L * .55, L - .1) if st[0] > 1 else (.1, L * .45)
    for uu in (hu0 + c0[0], hu0 + c0[1] - .3):
        pf.box(m, "paint", uu, uu + .3, hv0, hv0 + .3, F2, F2 + 2.8, bandc, .85)
    pf.box(m, "paint", hu0 + c0[0], hu0 + c0[1], hv0, hv0 + 3.5, F2 + 2.8, F2 + 3.1, bandc, .85, bottom=True)
    leds(m, pf, [(hu0 + u, hv0 + 1.5) for u in np.arange(c0[0] + .6, c0[1], 1.0)], F2 + 2.8)
    walls4(m, pf, rng, (hu0 + .4, hu0 + 3.0, hv1 - 3.4, hv1 - .3), F2, F2 + 2.6, "cwhite2", wall, .8, {}, fr)
    slab(m, pf, hu0 + .2, hu0 + 3.2, hv1 - 3.6, hv1 - .1, F2 + 2.6, .15, "cwhite2", wall, .8)
    c = pf.P(hu0 + 1.6, hv1 - 1.8, F2 + 2.75)
    tube(m, "metal", c, c + UP * 1.1, .45, .45, lin(30, 30, 32), .7, pf.seed, 12)
    drainpipes(m, pf, rng, (hu0, hu1, hv0, hv1), F2, ("left", "right"))
    if rng.random() < .5:
        att.append(dict(asset="V:VH_Bike" + str(rng.randint(0, 2)), u=W * .5, v=hv0 - .8, y=PL - .05, face="front", along=True))
    return dict(foot=(hu0, hu1, hv0, hv1), top=F2 + 3.1)


def pechs50(m, pf, rng, W, D, att):
    """old PECHS house (1950s-60s): villa_kit V3 body (chajjas, grilles, jaali), low wall with jaali panels, the owner's
    ornate gate model, louvred shutters, a big neem in the yard, heavy weathering"""
    st = dict(rng.choice(VK.STYLES["V3"]))
    st["a"] = .5
    gw = 4.3
    gu = W - gw - .5 if rng.random() < .5 else .5
    wallc = st["bwcol"]
    compound(m, pf, rng, W, D, dict(h=2.0, mat="ccream", col=wallc, a=.5, gates=[(gu, gu + gw, "P:SM_Gate", 2.6), ((gu - 1.4, gu - .4) if gu > W / 2 else (gu + gw + .4, gu + gw + 1.4)) + ("teal", 2.0)],
                                     grimy=True, cap=lin(200, 190, 172)), att)
    f = pf.face(m, "front", 0, W, 0, WALL_T)
    for u in np.arange(.6, W - 1.4, 2.4):                                                          # jaali panels in the wall
        if not any(g0 - 1.6 < u < g1 + .2 for g0, g1 in ((gu, gu + gw),)):
            f.box("cjaali", u, u + 1.0, 1.0, 1.75, .005, .012, (1, 1, 1), .6)
    pf.flat(m, "dust", WALL_T, W - WALL_T, WALL_T, D - WALL_T, P0 - .004, lin(186, 168, 136), .6)
    pf.flat(m, "slabs", gu, gu + gw, WALL_T, 5.0, P0, lin(176, 170, 160), .6)
    hu0, hu1, hv0, hv1 = 1.0, W - 1.0, 5.0, min(D - 2.5, 5.0 + max(10, W * .85))
    porch = "left" if gu < W / 2 else "right"
    top = VK.house(m, pf, st, rng, hu0, hu1, hv0, hv1, porch)
    grime(m, pf, rng, (hu0, hu1, hv0, hv1), PL + 2 * FH, 2.0)
    att.append(dict(asset="N:TR_Neem_" + rng.choice("AB"), u=W - 2.5 if gu < W / 2 else 2.5, v=3.0, y=P0, face="front", size=rng.uniform(.7, .9)))
    return dict(foot=(hu0, hu1, hv0, hv1), top=top)


def villa(kind):
    """the Clifton villa kit's own houses (V1 modern, V2 stone & stucco), with its boundary walls and gates"""
    def build(m, pf, rng, W, D, att):
        st = dict(rng.choice(VK.STYLES[kind]))
        gate_u = 1.0 if rng.random() < .5 else W - 6.0
        VK.boundary(m, pf, st, rng, W, D, gate_u, left=True, right=True)
        pf.flat(m, "slabs", .1, W - .1, -.03, D - WALL_T, P0, lin(214, 206, 192), .7)
        hu0, hu1, hv0, hv1 = 1.2, W - 1.2, 6.2, min(D - 3, 6.2 + max(11, W * .85))
        top = VK.house(m, pf, st, rng, hu0, hu1, hv0, hv1, "left" if gate_u < W / 2 else "right")
        VK.hedge(m, pf, WALL_T + .1, W - WALL_T - .1, WALL_T + .05, VK.WALL_H + rng.uniform(.3, 1.0), rng, flower=.4)
        return dict(foot=(hu0, hu1, hv0, hv1), top=top)
    return build


# (W, D) plot sizes each type is built for; the placement stretches an instance by at most ~15 %
TYPES = {
    "luxe": (luxe, [(20.1, 41), (27.4, 55)]),
    "medit": (medit, [(13.7, 30.5), (16, 30.5), (20.1, 41)]),
    "cubist": (cubist, [(13.7, 30.5), (16, 30.5), (20.1, 41)]),
    "dha80": (dha80, [(11.5, 22), (13.7, 30.5), (16, 30.5)]),
    "warm": (warm, [(11.5, 22), (13.7, 30.5), (16, 30.5)]),
    "bahria": (bahria, [(7.6, 13.7), (9.5, 16), (11.5, 20)]),
    "row": (row, [(7.6, 13.7), (9.5, 16)]),
    "seventies": (seventies, [(11.5, 20), (13.7, 24), (16, 27)]),
    "newbuild": (newbuild, [(7.6, 13.7), (9.5, 16), (11.5, 20)]),
    "pechs50": (pechs50, [(11.5, 22), (13.7, 27), (16, 30.5)]),
    "V1": (villa("V1"), [(13.7, 30.5), (16, 30.5), (20.1, 41)]),
    "V2": (villa("V2"), [(13.7, 30.5), (16, 30.5), (20.1, 41)]),
}


def build(kind, W, D, seed, origin=(0.0, 0.0), t=(1.0, 0.0), n=(0.0, 1.0)):
    """one plot of `kind`; returns (mesh, info) with info = dict(foot, top, attach)"""
    fn = TYPES[kind][0]
    rng = random.Random(seed)
    m = K.Mesh()
    pf = PF(origin, t, n, rng.random())
    att = []
    info = fn(m, pf, rng, W, D, att)
    info["attach"] = att
    return m, info
