"""3D facade units for the generic OSM city (not the hero streets). Each unit covers one window bay x one storey and
is a 24 cm thick facade skin with a real opening (reveals back to the old wall), frames, sill, sunshade, grilles,
balconies, AC units, shop openings, so the flat chunk walls get real depth. Units are instanced (tools/city/plan.py).

Unit space (glTF / kit mesh space): x = out of the wall, y = up from the storey floor, z = along the wall.
The old wall face is at x = 0, the skin face at x = T. Nominal bay W = 3 m (instances are scaled along z to the real
bay), storey H = 3.2 m. Materials: kit names (MI_Hero_* in Unreal) plus 'skin' = wall plaster tinted per instance.
  tools/.venv/bin/python tools/city/modules.py      -> build/city/modules/*.glb + modules.json"""
import json
import random
import sys
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "hero"), str(ROOT / "tools" / "unreal")]
import kit as K  # noqa: E402
from kit import lin  # noqa: E402

OUT = ROOT / "build" / "city" / "modules"
T, W, H = 0.24, 3.0, 3.2
WHITE = (1.0, 1.0, 1.0)


SOFT = (0, 7, 10, 11, 12)                                       # grey / pale grime runs (no orange rust)
PATCHES = (3, 6, 13, 16, 18, 21, 22)                           # damp, soot, flaked plaster


def frame(m, seed=0.37):
    """kit Frame on the skin face: P(u, v, w) = (T + w, v, u - W/2); the old wall is at w = -T."""
    return K.Frame(m, (T, -W / 2), (T, W / 2), (1.0, 0.0), seed)


def skin(f, st, v0, v1, holes, ends=True):
    """skin slab from v0 to v1 with openings; reveals run back to the old wall. End faces close the slab where a wall
    stops (inside a run of units they sit inside the neighbour and are never seen). Stone styles use 'skinstone'."""
    mat = "skinstone" if st["fam"] == "stone" else "skin"
    f.wall(mat, 0, W, v0, v1, holes, WHITE)
    if v0 > 0.01:                                                # underside when the slab starts above the floor
        f.m.quad(mat, [f.P(0, v0, -T), f.P(W, v0, -T), f.P(W, v0, 0), f.P(0, v0, 0)], -f.up, [(0, 0), (W, 0), (W, T), (0, T)], WHITE, .6, f.seed)
    if ends:
        for u, n in ((0.0, -f.d), (W, f.d)):
            f.m.quad(mat, [f.P(u, v0, -T), f.P(u, v0, 0), f.P(u, v1, 0), f.P(u, v1, -T)], n,
                     [(0, -v0), (T, -v0), (T, -v1), (0, -v1)], WHITE, 1.0, f.seed)
    f.m.quad(mat, [f.P(0, v1, -T), f.P(W, v1, -T), f.P(W, v1, 0), f.P(0, v1, 0)], f.up, [(0, 0), (W, 0), (W, T), (0, T)], WHITE, .8, f.seed)


def band(f, st, v0=-0.06, v1=0.12, d=0.07):
    """floor slab band at the bottom of the storey, full bay width so the units join into one line"""
    f.box(st["bandmat"], 0, W, v0, v1, 0, d, st["trim"], .7, bottom=True)


# --------------------------------------------------------------- styles
# one style per building; colours of trims and frames. 'skin' takes the building's own wall colour in the game.
def S(name, fam, **k):
    d = dict(name=name, fam=fam, mat="plaster", wall=WHITE, wall2=WHITE, trim=K.Trim(lin(210, 204, 192)), frame=lin(90, 70, 52),
             win="grille", arch=0, balc=["iron"], chajja=0.0, surround=False, bandmat="concrete", ww=1.5, sill=0.9, head=2.35,
             bal_p=0.0, ac_p=0.25, iron=(.05, .05, .055), alu=False, fin=False)
    d.update(k)
    return d


STYLES = [
    # apartment blocks of the 60s-90s: concrete sunshades (chhajja), steel grilles, ACs, cage / parapet balconies
    S("apt-chhajja", "apartment", win=["grille", "grille", "grille", "shutter"], chajja=1.0, balc=["cage", "parapet"], trim=K.Trim(lin(196, 192, 182)), frame=lin(70, 74, 72), bal_p=.35),
    S("apt-jali", "apartment", win=["grille", "shutter"], chajja=.6, balc=["jali", "iron"], trim=K.Trim(lin(222, 214, 196)), frame=lin(110, 80, 56), ww=1.3, bal_p=.3),
    S("apt-fins", "apartment", win=["grille", "grille", "shutter"], chajja=1.0, fin=True, balc=["parapet", "cage"], trim=K.Trim(lin(186, 182, 174)), frame=lin(60, 62, 64), ww=1.6, bal_p=.4),
    # colonial Saddar stone: arched or tall openings, louvred shutters, moulded surrounds, iron balconies
    S("stone-arch", "stone", mat="stone", bandmat="stone", arch=1, win="shutter", surround=True, balc=["iron"], frame=lin(70, 92, 84),
      trim=K.Trim(lin(236, 226, 206)), ww=1.15, sill=0.7, head=2.75, bal_p=.3, ac_p=.08),
    S("stone-flat", "stone", mat="stone", bandmat="stone", win="shutter", surround=True, balc=["iron", "parapet"], frame=lin(84, 60, 44),
      trim=K.Trim(lin(230, 218, 196)), ww=1.2, sill=0.75, head=2.65, bal_p=.35, ac_p=.1),
    S("apt-painted", "apartment", win=["grille", "shutter"], chajja=.8, balc=["iron", "cage", "parapet"], trim=K.Trim(lin(232, 226, 214)), frame=lin(64, 98, 92), ww=1.4, bal_p=.45, ac_p=.3),
    # plain concrete blocks: wide aluminium sliders, tinted glass, deep slab bands
    S("block-alu", "block", win="alu", alu=True, balc=["parapet"], trim=K.Trim(lin(170, 168, 162)), ww=2.1, sill=1.0, head=2.3, bal_p=.15, ac_p=.3),
    S("block-ribbon", "block", win="alu", alu=True, fin=True, balc=["cage"], trim=K.Trim(lin(206, 204, 198)), ww=2.4, sill=0.95, head=2.4, bal_p=.1, ac_p=.3),
    # houses: grilled windows under thin wide sunshades
    S("house", "bungalow", win="grille", chajja=1.0, balc=["parapet"], trim=K.Trim(lin(238, 232, 220)), frame=lin(240, 240, 236), ww=1.5, bal_p=.15, ac_p=.3),
    S("house-old", "bungalow", win=["grille", "shutter"], chajja=.7, balc=["iron"], trim=K.Trim(lin(216, 206, 186)), frame=lin(96, 120, 110), ww=1.3, bal_p=.1, ac_p=.25),
]
FAMILY_STYLES = {}
for i, s in enumerate(STYLES):
    FAMILY_STYLES.setdefault(s["fam"], []).append(i)


# ------------------------------------------------------------- openings
def alu_window(f, rng, st, u0, u1, v0, v1):
    """aluminium sliding window: silver frame, two or three panes, a curtain or blind behind some"""
    alu = lin(178, 182, 184)
    back = -0.17
    curtain = rng.random() < .45
    f.rect("fabric" if curtain else "glass", u0, u1, v0, v1, back - .02, rng.choice(K.CLOTH) if curtain else (.02, .024, .03), .7)
    f.rect("glass", u0, u1, v0, v1, back + .03, (.05, .06, .07), .7) if not curtain else None
    k = 3 if u1 - u0 > 2.2 else 2
    fr = .05
    for i in range(k + 1):
        u = u0 + (u1 - u0) * i / k
        f.box("metal", max(u - fr / 2, u0), min(u + fr / 2, u1), v0, v1, back, back + .06, alu, .9, top=False, bottom=False)
    for v in (v0, v1 - fr):
        f.box("metal", u0, u1, v, v + fr, back, back + .06, alu, .9)
    if rng.random() < .5:                                        # transom
        f.box("metal", u0, u1, v1 - .45, v1 - .41, back, back + .05, alu, .9)


def opening(f, rng, st, u0, u1, v0, v1, arch=0, grille=None):
    """window in the skin hole u0..u1 x v0..v1 (the hole itself is cut by skin())"""
    if st["alu"]:
        alu_window(f, rng, st, u0, u1, v0, v1)
    else:
        st2 = dict(st)
        if grille is not None:
            st2["win"] = grille
        st2["chajja"] = 0.0                                       # own sunshade below, sized to the skin
        K.window(f, rng, st2, u0, u1, v0, v1, arch)
    # sill
    f.box(st["bandmat"] if st["fam"] == "stone" else "concrete", u0 - .1, u1 + .1, v0 - .09, v0, 0, .13, st["trim"], .55)
    # sunshade (chhajja): a thin projecting concrete slab with a drip edge, the signature of Karachi blocks
    if rng.random() < st["chajja"]:
        d = rng.choice((.5, .6, .75))
        f.box("concrete", u0 - .3, u1 + .3, v1 + .1, v1 + .2, 0, d, st["trim"], .55)
        f.box("concrete", u0 - .3, u1 + .3, v1 + .02, v1 + .1, d - .05, d, st["trim"], .5)
        if st["fin"]:
            for u in (u0 - .3, u1 + .22):
                f.box("concrete", u, u + .08, v0 - .1, v1 + .2, 0, d, st["trim"], .55)
    elif st["fin"]:                                              # vertical fins without the slab
        for u in (u0 - .16, u1 + .08):
            f.box("concrete", u, u + .08, v0 - .1, v1 + .1, 0, .38, st["trim"], .55)
    # rain streaks under the sill
    if rng.random() < .4:
        ww = (u1 - u0) * rng.uniform(.5, .8)
        K.decal(f, rng, rng.choice(SOFT), (u0 + u1) / 2 + rng.uniform(-.2, .2), max(v0 - .1 - ww * .55, .05), ww, ww * .55, .012, .45)


def cooler(f, rng, u, v):
    """desert air cooler pushed into the lower half of a window (very common in Karachi flats)"""
    c = lin(*rng.choice(((196, 190, 176), (160, 150, 130), (120, 132, 140), (210, 206, 196))))
    f.box("metal", u - .4, u + .4, v, v + .85, -.05, .45, c, .5, back=True)
    for k in range(9):                                                         # louvred pad
        vv = v + .08 + k * .08
        f.box("metal", u - .34, u + .34, vv, vv + .03, .45, .47, tuple(x * .7 for x in c), .5)
    f.box("metal", u - .45, u + .45, v - .06, v, -.05, .5, (.08, .08, .08), .5)


def hole(st, ground=False):
    c, hw = W / 2, st["ww"] / 2
    v0, v1 = (1.0, 2.45) if ground and st["fam"] != "stone" else (st["sill"], st["head"])
    return c - hw, c + hw, v0, v1


# ----------------------------------------------------------------- units
def unit_window(st, seed, ac=False, ground=False, low=0.0):
    """one storey with one window; low > 0 leaves the bottom of the storey open (sign band above a shop)"""
    m, rng = K.Mesh(), random.Random(seed)
    f = frame(m, seed / 97 % 1)
    a, b, v0, v1 = hole(st, ground)
    ar = st["arch"]
    skin(f, st, max(low, 0.0), H, [(a, b, v0, v1, ar)])
    if low > 0:
        f.rect("plaster", 0, W, -.08, low, -T + .01, lin(196, 188, 172), .75)  # recessed sign band (old wall is cut away), overlaps the shop lintel
        band(f, st)
    if low <= 0:
        band(f, st)
    opening(f, rng, st, a, b, v0, v1, ar, grille="grille" if ground and not st["alu"] else None)
    if st["surround"] and not ar:                                # pediment over colonial windows
        f.box(st["bandmat"], a - .3, b + .3, v1 + .1, v1 + .28, 0, .16, st["trim"], .75)
    if not ground and low <= 0:
        r = rng.random()
        if r < .18 and not st["alu"] and st["fam"] != "stone":           # no desert coolers on colonial stone
            cooler(f, rng, (a + b) / 2, v0 + .02)
        elif r < .34:
            K.laundry(f, rng, a - .2, b + .2, v0 - .05, .16)
            f.rod("metal", (a - .25, v0 - .05, .16), (b + .25, v0 - .05, .16), .006, (.2, .2, .2))
    if ac:
        u = rng.choice((a - .55, b + .55)) if rng.random() < .5 else (a + b) / 2
        K.ac_unit(f, rng, u, max(v0 - .75, .15) if not ground else 2.55, 0.0)
    if not ground and low <= 0:
        if rng.random() < .45:                                   # grime running down from the slab edge above
            ww = rng.uniform(.5, 1.2)
            K.decal(f, rng, rng.choice(SOFT), rng.uniform(.4, W - .4), H - .12 - ww * 1.3, ww, ww * 1.3, .011, .45)
        if rng.random() < .25:                                   # damp or patched plaster
            ww = rng.uniform(.4, .8)
            K.decal(f, rng, rng.choice(PATCHES), rng.choice((rng.uniform(.3, a - .2), rng.uniform(b + .2, W - .3))), rng.uniform(.3, 2.2), ww, ww, .011, .6)
        if rng.random() < .05:                                   # boarded up: plywood behind the grille
            f.rect("wood", a, b, v0, v1, -.12, lin(150, 120, 86), .5)
    if ground:                                                   # plinth: darker, damp base
        f.box("plasterold", 0, W, 0, .55, 0, .03, lin(150, 140, 126), .3)
    return m


def unit_balcony(st, seed):
    m, rng = K.Mesh(), random.Random(seed)
    f = frame(m, seed / 97 % 1)
    a, b = W / 2 - .95, W / 2 + .95
    skin(f, st, 0, H, [(a, b, .06, 2.45, 0)])
    band(f, st)
    curtain = rng.random() < .5
    f.rect("fabric" if curtain else "glass", a, b, .06, 2.45, -T + .03, rng.choice(K.CLOTH) if curtain else (.02, .024, .028), .6)
    for u0, u1 in ((a, a + .07), (b - .07, b), ((a + b) / 2 - .035, (a + b) / 2 + .035)):
        f.box("wood", u0, u1, .06, 2.45, -T + .03, -T + .1, st["frame"], .85)
    f.box("wood", a, b, 2.38, 2.45, -T + .03, -T + .1, st["frame"], .85)
    kind = rng.choice(st["balc"])
    K.balcony(f, rng, st, kind, .12, W - .12, 0.0, rng.choice((.85, 1.0, 1.1)), H - .1)
    return m


SHOP_STATE = ["open", "open", "closed", "open", "half", "closed"]      # variant -> state (Saddar: about half the shops open)


def unit_shop(st, seed, state="open"):
    """ground-floor shop bay: pillars, lintel, a 2.6 m deep shop behind (shelves with stock photos, counter, tube light),
    or a steel shutter pulled down. The old flat wall behind is cut away (tools/city/strip.py)."""
    m, rng = K.Mesh(), random.Random(seed)
    f = frame(m, seed / 97 % 1)
    p, top, D = .22, 2.95, 2.6
    skin(f, st, 0, H, [(p, W - p, 0.0, top, 0)], ends=True)
    f.box("concrete", 0, W, top, H, 0, .1, lin(150, 144, 134), .45)            # lintel / shutter box up to the next storey
    f.box("metal", p, W - p, top - .17, top, -T + .02, -T + .2, lin(90, 92, 94), .45)
    f.box("concrete", p, W - p, 0, .16, -T - .02, .28, lin(140, 134, 124), .35)   # step
    b0 = -T                                                                        # old wall plane
    sc = lin(*rng.choice(((120, 128, 132), (74, 98, 116), (64, 96, 80), (132, 112, 84), (110, 60, 52), (150, 148, 142))))
    if state in ("closed", "half"):
        vb = .16 if state == "closed" else rng.uniform(1.3, 1.8)
        if rng.random() < .3:
            uu = rng.uniform(0, 1.6)
            f.rect("shutterp", p, W - p, vb, top - .17, -.2, (1, 1, 1), .85, [(uu, -vb), (uu + W - 2 * p, -vb), (uu + W - 2 * p, -top), (uu, -top)])
        else:
            f.rect("shutter", p, W - p, vb, top - .17, -.2, tuple(min(1, c * 1.9) for c in sc), rng.uniform(.5, .95))
        f.box("metal", p, W - p, vb - .02, vb + .06, -.23, -.15, (.06, .06, .06), .5)
        if state == "closed":
            f.box("metal", W / 2 - .05, W / 2 + .05, .2, .34, -.16, -.1, (.3, .26, .18), .6)   # padlock
    if state != "closed" or True:
        # the room behind (also behind a closed shutter, so a half-open one shows it and nothing is hollow)
        wl = lin(*rng.choice(((188, 182, 160), (150, 172, 160), (200, 176, 140), (150, 150, 158))))
        P = f.P
        for u, n in ((p, f.d), (W - p, -f.d)):
            m.quad("plaster", [P(u, .16, b0 - D), P(u, .16, b0), P(u, top, b0), P(u, top, b0 - D)], n, [(0, 0), (D, 0), (D, -top), (0, -top)], wl, .5, f.seed)
        m.quad("slabs", [P(p, .16, b0 - D), P(W - p, .16, b0 - D), P(W - p, .16, b0), P(p, .16, b0)], f.up, [(p, -D), (W - p, -D), (W - p, 0), (p, 0)], (1, 1, 1), .45, f.seed)
        m.quad("concrete", [P(p, top, b0 - D), P(W - p, top, b0 - D), P(W - p, top, b0), P(p, top, b0)], -f.up, [(p, -D), (W - p, -D), (W - p, 0), (p, 0)], wl, .5, f.seed)
        cat = rng.choice((0, 0, 1, 2, 3, 4, 5, 7, 8))
        f.rect("goods", p, W - p, .16, top - .1, b0 - D, (1, 1, 1), 1, K.goods_uv(cat, 1.0))         # back wall: stocked shelves
        for u, n, sgn in ((p, f.d, 1), (W - p, -f.d, -1)):                                         # side shelves
            q = K.goods_uv(rng.choice((0, 1, 2, 3, 4, 5, 7, 8)), .7, rng.random())
            m.quad("goods", [P(u + sgn * .01, .5, b0 - D + .1), P(u + sgn * .01, .5, b0 - .5), P(u + sgn * .01, top - .3, b0 - .5), P(u + sgn * .01, top - .3, b0 - D + .1)], n,
                   q if sgn > 0 else [q[1], q[0], q[3], q[2]], (1, 1, 1), 1, f.seed)
        f.box("tubelight", W / 2 - .6, W / 2 + .6, top - .08, top - .03, b0 - D * .5 - .03, b0 - D * .5 + .03, (1, 1, 1))
        if rng.random() < .75:                                                                     # counter
            c0 = rng.uniform(p + .1, p + .5)
            f.box("wood", c0, c0 + 1.3, .16, 1.1, b0 - 1.2, b0 - .6, lin(*rng.choice(((150, 96, 60), (70, 110, 120), (190, 180, 160)))), .6)
            f.box("wood", c0 - .03, c0 + 1.33, 1.1, 1.14, b0 - 1.24, b0 - .56, lin(70, 56, 44), .7)
    for u0, u1 in ((0, p), (W - p, W)):                                             # pillar fronts with posters
        f.box("plasterold", u0, u1, 0, top, 0, .03, lin(200, 192, 178), .4)
        for _ in range(rng.choice((0, 1, 1, 2))):
            ww = rng.uniform(.14, .18)
            K.decal(f, rng, rng.choice(K.POSTER), (u0 + u1) / 2, rng.uniform(1.0, 2.2), ww, ww * 1.3, .045)
    for k in range(rng.randint(1, 4)):                                               # cables along the fascia, unit to unit
        v = 3.2 + rng.uniform(0, .5)
        K.catenary(m, f.P(-.02, v + rng.uniform(-.05, .05), .14 + .03 * k), f.P(W + .02, v + rng.uniform(-.05, .05), .14 + .03 * k), rng.uniform(.04, .25), rng.uniform(.007, .013), rng, 6)
    if state != "closed" and rng.random() < .65:                                    # awning over open shops
        ext, drop, col = rng.uniform(.9, 1.4), rng.uniform(.25, .5), rng.choice(K.AWN)
        n = 6
        for k in range(n):
            u0, u1 = p + (W - 2 * p) * k / n, p + (W - 2 * p) * (k + 1) / n
            s0, s1 = .06 * np.sin(k * 2.1), .06 * np.sin((k + 1) * 2.1)
            A0, A1 = f.P(u0, top, .1), f.P(u1, top, .1)
            B0, B1 = f.P(u0, top - drop + s0, .1 + ext), f.P(u1, top - drop + s1, .1 + ext)
            m.quad("fabric", [A0, A1, B1, B0], f.up * .85 + f.n * .5, [(u0, 0), (u1, 0), (u1, ext), (u0, ext)], col, .55, f.seed)
            m.quad("fabric", [B0, B1, B1 - f.up * .18, B0 - f.up * .18], f.n, [(u0, 0), (u1, 0), (u1, .2), (u0, .2)], tuple(c * .8 for c in col), .6, f.seed)
        for u in (p + .04, W - p - .04):
            f.rod("metal", (u, top - .1, 0), (u, top - drop, .1 + ext), .016, (.06, .06, .06))
    return m


def unit_door(st, seed):
    """ground-floor bay with the stair entrance: recessed opening, canopy, own door (wood or steel), meter boxes"""
    m, rng = K.Mesh(), random.Random(seed)
    f = frame(m, seed / 97 % 1)
    a, b = W / 2 - .75, W / 2 + .75
    skin(f, st, 0, H, [(a, b, 0.0, 2.75, 0)])
    band(f, st)
    f.rect("plasterold", a, b, 0, 2.75, -T + .01, lin(170, 160, 146), .4)           # back wall of the entrance (1 cm off the old wall: no flicker)
    steel = rng.random() < .5
    dc = lin(*rng.choice(((60, 72, 80), (92, 60, 40), (70, 84, 90), (110, 120, 110)))) if steel else lin(*rng.choice(((96, 62, 40), (70, 48, 34), (120, 84, 54))))
    f.box("wood", a + .1, b - .1, .12, 2.3, -T, -T + .06, lin(60, 48, 40), .5)      # frame
    for k, (u0, u1) in enumerate(((a + .16, W / 2 - .01), (W / 2 + .01, b - .16))):
        f.box("metal" if steel else "wood", u0, u1, .14, 2.25, -T + .05, -T + .09, dc, .7)
        if not steel:                                                              # panels
            for v0, v1 in ((.35, 1.05), (1.25, 2.05)):
                f.box("wood", u0 + .08, u1 - .08, v0, v1, -T + .09, -T + .11, tuple(c * .85 for c in dc), .7)
        else:
            for v in np.arange(.4, 2.2, .3):
                f.box("metal", u0 + .04, u1 - .04, v, v + .03, -T + .09, -T + .1, tuple(c * .8 for c in dc), .7)
    f.box("concrete", a - .15, b + .15, 2.75, 2.92, 0, .55, st["trim"], .5)        # canopy slab over the door
    f.box("concrete", a - .05, b + .05, 0, .12, -T, .35, lin(140, 134, 124), .35)  # door step
    f.box("plasterold", 0, a, 0, .55, 0, .03, lin(150, 140, 126), .3)
    f.box("plasterold", b, W, 0, .55, 0, .03, lin(150, 140, 126), .3)
    for k in range(rng.randint(2, 5)):                                              # meter boxes beside the door
        u = b + .12 + (k % 3) * .2
        f.box("metal", u, u + .17, 1.4 + (k // 3) * .3, 1.66 + (k // 3) * .3, 0, .12, lin(120, 124, 120), .5)
    return m


def unit_cap(st, seed):
    """top of the wall: skin over the old 1 m parapet, a moulded cornice and a coping"""
    m, rng = K.Mesh(), random.Random(seed)
    f = frame(m, seed / 97 % 1)
    skin(f, st, 0, 1.0, [])
    tm = st["bandmat"]
    if st["fam"] == "stone":
        f.box(tm, -.04 if False else 0, W, -.22, -.06, 0, .2, st["trim"], .7)
        f.box(tm, 0, W, -.06, .12, 0, .34, st["trim"], .65)
        for k in range(5):                                                         # dentils
            u = (k + .5) * W / 5
            f.box(tm, u - .07, u + .07, -.36, -.22, 0, .12, st["trim"], .7)
    else:
        f.box(tm, 0, W, -.08, .1, 0, .16, st["trim"], .6)
    f.box("concrete", 0, W, 1.0, 1.08, -T - .3, .05, st["trim"], .6, bottom=True)  # coping over skin + old parapet
    if rng.random() < .5:                                                          # grime from the coping down
        ww = rng.uniform(.8, 1.6)
        K.decal(f, rng, rng.choice(SOFT), rng.uniform(.6, W - .6), 1.0 - ww, ww, ww, .012, .45)
    return m


def unit_corner(st, seed):
    """square column at an outside corner (fills the notch where two skins meet), one storey tall"""
    m = K.Mesh()
    f = K.Frame(m, (0.0, 0.0), (0.0, T), (1.0, 0.0), seed / 97 % 1)    # u along z 0..T, w out along x 0..T
    f.box("skinstone" if st["fam"] == "stone" else "skin", 0, T, 0, H, 0, T, WHITE, 1.0, top=False, bottom=False)
    if st["fam"] == "stone":                                               # quoins
        for k in range(4):
            v = k * .8 + (.4 if k % 2 else 0)
            f.box(st["bandmat"], -.03, T + .03, v, v + .35, T - .02, T + .03, st["trim"], .75)
    return m


KINDS = {"win": 5, "winac": 2, "bal": 3, "gwin": 2, "shop": 6, "door": 2, "low": 2, "cap": 1, "corner": 1}


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    from export_for_unreal import GLBWriter
    cat, tris = {}, 0
    for si, st in enumerate(STYLES):
        for kind, nv in KINDS.items():
            if kind == "shop" and st["fam"] in ("bungalow",):
                continue
            for v in range(nv):
                seed = 1000 * si + 37 * v + zlib.crc32(kind.encode()) % 997
                m = {"win": lambda: unit_window(st, seed), "winac": lambda: unit_window(st, seed, ac=True),
                     "bal": lambda: unit_balcony(st, seed), "gwin": lambda: unit_window(st, seed, ground=True),
                     "shop": lambda: unit_shop(st, seed, SHOP_STATE[v]), "door": lambda: unit_door(st, seed),
                     "low": lambda: unit_window(st, seed, low=0.95), "cap": lambda: unit_cap(st, seed),
                     "corner": lambda: unit_corner(st, seed)}[kind]()
                name = f"CM_{st['name'].replace('-', '_')}_{kind}{v}"
                w = GLBWriter()
                prims = m.prims()
                if kind not in ("gwin", "shop", "door"):
                    for p in prims:                     # M_Hero darkens the bottom 1.5 m as a damp base: not on upper storeys
                        p["uv1"][:, 0] += 20.0
                w.mesh(name, prims)
                w.write(OUT / f"{name}.glb")
                n = m.ntris()
                tris += n
                cat[name] = dict(style=si, fam=st["fam"], kind=kind, tris=n, mats=sorted({p["material"][0] for p in prims}))
    (OUT / "modules.json").write_text(json.dumps(dict(T=T, W=W, H=H, styles=[s["name"] for s in STYLES], units=cat), indent=1))
    print(f"{len(cat)} units, {tris:,} triangles, avg {tris // len(cat)} -> {OUT}")
    return cat


if __name__ == "__main__":
    build()
