"""Trunks + twig anchors for trees (twigs = Epic's scanned ones, added in Unreal) and real-blade grass clumps.
-> build/hero/nature/NT_*.glb + trees.json   (x, y up, z; metres)"""
import json, math, random, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter
import kit as K
OUT = ROOT / "build/hero/nature"; OUT.mkdir(parents=True, exist_ok=True)
V = lambda *a: np.array(a, float); info = {}
def save(n, m): w = GLBWriter(); w.mesh(n, m.prims()); w.write(OUT / f"{n}.glb"); print(n, m.ntris())
def tree(name, seed, H, spread, trunk):
    """natural crown: leaning forked trunk, limbs that reach up then out, drooping tips"""
    r, m, tw = random.Random(seed), K.Mesh(), []
    def limb(p, d, l, rad, lvl):
        n = 5 if lvl < 2 else 3; pts = [p]; d = d / np.linalg.norm(d)
        for i in range(n):
            d = d + V(r.gauss(0, .13), r.gauss(0, .06) + (.05 if lvl == 1 else -.03 * lvl), r.gauss(0, .13)); d /= np.linalg.norm(d); pts.append(pts[-1] + d * l / n)
        for i in range(n):
            a, b = rad * (1 - .5 * i / n), rad * (1 - .5 * (i + 1) / n)
            K.tube(m, "bark", pts[i], pts[i + 1], a, b, (1, 1, 1), 1, 0, max(4, 10 - lvl * 2))
        if lvl >= 2:
            for i in range(1, n + 1):
                for _ in range(2 if i < n else 3):
                    q = d + V(r.gauss(0, .7), r.gauss(0.1, .45), r.gauss(0, .7)); tw.append([*pts[i], *(q / np.linalg.norm(q)), r.uniform(.8, 1.25), r.randrange(5), r.uniform(0, 360)])
        if lvl >= 3: return
        kids = {0: r.randint(4, 5), 1: r.randint(4, 5), 2: r.randint(2, 3)}[lvl]
        for k in range(kids):
            i = n if lvl == 0 else r.randint(2, n); t = 2 * math.pi * (k + r.uniform(-.3, .3)) / kids; out = spread * (.75 if lvl == 0 else .9)
            side = V(math.cos(t) * out, .8 if lvl == 0 else r.uniform(.15, .6), math.sin(t) * out)
            limb(pts[i], d * .55 + side, l * r.uniform(.62, .8) if lvl else l * r.uniform(.85, 1.1), rad * (.52 if lvl == 0 else .5), lvl + 1)
    limb(V(0, -.15, 0), V(r.uniform(-.14, .14), 1, r.uniform(-.14, .14)), H * trunk, .028 * H, 0)
    leaves(m, r, [(V(*t[:3]), V(*t[3:6])) for t in tw], .46)
    top = max(t[1] for t in tw) + .4; save(name, m); info[name] = dict(height=top, trunk_r=.028 * H, trunk_h=H * trunk); print("  height", round(top, 1))
    for q in (m.q, m.t):                                         # _Unit: 1 m tall, for the city's scaled instances (which are stretched wider)
        for k in q: q[k] = [(np.asarray(x[0]) / top * V(.72, 1, .72), *x[1:]) for x in q[k]]
    save(name + "_Unit", m); info[name + "_Unit"] = dict(height=1, trunk_r=.028 * H / top * .72, trunk_h=H * trunk / top)
def leaves(m, r, anchors, size):
    """the user's neem sprays as hanging cards; normals point out of the crown so it shades like one soft volume"""
    C = np.mean([a for a, _ in anchors], 0); g = [K.lin(*c) for c in ((70, 92, 48), (84, 102, 54), (60, 80, 42), (98, 108, 64))]
    for p, d in anchors:
        for _ in range(2):
            c, s = p + V(r.gauss(0, .12), r.gauss(-.08, .1), r.gauss(0, .12)) + d * .12, size * r.uniform(.75, 1.3); h = r.choice((0, .5))
            a = V(r.gauss(0, 1), r.gauss(0, .2), r.gauss(0, 1)); a /= np.linalg.norm(a); b = V(r.gauss(0, .5), 1, r.gauss(0, .5)); b -= a * (a @ b); b /= np.linalg.norm(b)
            o = (c - C) * V(1, .8, 1) + V(0, .9, 0); o /= np.linalg.norm(o)
            m.quad("foliage", [c - a * s - b * s, c + a * s - b * s, c + a * s + b * s, c - a * s + b * s], np.tile(o, (4, 1)), [(h, 1), (h + .5, 1), (h + .5, 0), (h, 0)], r.choice(g), 1)
def bush(name, seed):
    r, m, A = random.Random(seed), K.Mesh(), []
    for i in range(11):
        t, e = r.uniform(0, 6.28), r.uniform(.25, 1.3); d = V(math.cos(t) * math.cos(e), math.sin(e), math.sin(t) * math.cos(e)); L_ = r.uniform(.3, .75); K.tube(m, "bark", V(0, -.1, 0), d * L_, .022, .008, (1, 1, 1), 1, 0, 5)
        for q in (.45, .7, .95): A.append((d * L_ * q + V(r.gauss(0, .08), 0, r.gauss(0, .08)), d))
    leaves(m, r, A, .2); save(name, m)
def grass(name, seed, n, hmin, hmax, lean, cols, rad):
    r, m = random.Random(seed), K.Mesh()
    for _ in range(n):
        a, d = r.uniform(0, 2 * math.pi), rad * math.sqrt(r.random()); h, w, le = r.uniform(hmin, hmax), r.uniform(.005, .011), r.uniform(.3, 1) * lean; b = r.uniform(0, 2 * math.pi); f = V(math.cos(b), 0, math.sin(b)); s = V(-f[2], 0, f[0]); p = V(d * math.cos(a), 0, d * math.sin(a)); c = r.choice(cols); P = []
        for t in (0, .4, .75): q = p + V(0, h * t * (1 - .25 * le * t), 0) + f * h * le * t * t * .8; P.append((q - s * w * (1 - t * .7), q + s * w * (1 - t * .7)))
        tip = p + V(0, h * (1 - .25 * le), 0) + f * h * le * .8; nn = V(0, 1, 0) + f * .12
        for (a0, b0), (a1, b1), k in zip(P[:-1], P[1:], (.62, .85)): m.quad("blade", [a0, b0, b1, a1], nn, [(0, 0)] * 4, tuple(x * k for x in c), 1)
        m.tri("blade", [P[-1][0], P[-1][1], tip], nn, [(0, 0)] * 3, c, 1)
    save(name, m)
L = K.lin; DRY = [L(*c) for c in ((188, 172, 104), (168, 160, 86), (144, 148, 74), (204, 186, 126), (132, 140, 70))]; GREEN = [L(*c) for c in ((132, 150, 74), (116, 138, 64), (148, 158, 80), (166, 164, 92), (108, 130, 62))]
tree("NT_TreeA", 5, 8.5, 1.0, .34); tree("NT_TreeB", 21, 7.4, 1.25, .28); tree("NT_TreeC", 34, 9.6, .85, .38)
grass("NT_GrassLawn", 1, 34, .07, .2, .9, GREEN, .36); grass("NT_GrassMix", 2, 30, .12, .38, .8, GREEN[:3] + DRY[:3], .34); grass("NT_GrassTall", 3, 34, .3, .85, .75, DRY + GREEN[:2], .3)
bush("NT_Bush", 6)
(OUT / "trees.json").write_text(json.dumps(info))
