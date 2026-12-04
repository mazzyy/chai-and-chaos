"""Wooden pieces of the forest valley (tools/city/valley_terrain.py): two lake jetties on piles, the railing along the
path (posts + two rails, on the downhill side), wooden stairs where the path is steep, a bench by the lake.
Built in valley-local metres (x east, y up, z south; pivot = valley centre) on the terrain heights.
  tools/.venv/bin/python tools/city/valley_kit.py   -> build/city/valley/kit/VK_*.glb + kit.json"""
import json
import math
import random
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "hero"), str(ROOT / "tools" / "unreal")]
import kit as K  # noqa: E402
from kit import lin, tube  # noqa: E402
import export_for_unreal as E  # noqa: E402
V = ROOT / "build" / "city" / "valley"
OUT = V / "kit"
UP = np.array([0, 1.0, 0])
WOOD = [lin(118, 86, 58), lin(104, 76, 52), lin(132, 98, 66), lin(96, 72, 50), lin(124, 92, 60)]


class Terrain:
    def __init__(self):
        self.m = json.loads((V / "valley.json").read_text())
        self.H = np.load(V / "core_h.npy")
        self.half, self.step = self.m["core"], self.m["step"]

    def h(self, x, z):
        u = (np.asarray(x, float) + self.half) / self.step
        v = (np.asarray(z, float) + self.half) / self.step
        n = self.H.shape[0] - 1
        i0 = np.clip(np.floor(u).astype(int), 0, n - 1); j0 = np.clip(np.floor(v).astype(int), 0, n - 1)
        fu, fv = np.clip(u - i0, 0, 1), np.clip(v - j0, 0, 1)
        H = self.H
        return (H[j0, i0] * (1 - fu) + H[j0, i0 + 1] * fu) * (1 - fv) + (H[j0 + 1, i0] * (1 - fu) + H[j0 + 1, i0 + 1] * fu) * fv


def plank(m, a, b, w, t, y, col, mat="wood"):
    """flat plank from a to b (x, z), width w across, thickness t, top at y"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a; L = np.linalg.norm(d); d /= L
    n = np.array([-d[1], d[0]]) * w / 2
    P = lambda p, yy: np.array([p[0], yy, p[1]])
    c = [a + n, b + n, b - n, a - n]
    top = [P(q, y) for q in c]; bot = [P(q, y - t) for q in c]
    m.quad(mat, top, UP, [(0, 0), (L, 0), (L, w), (0, w)], col, .6)
    m.quad(mat, bot[::-1], -UP, [(0, 0), (L, 0), (L, w), (0, w)], col, .5)
    for i in range(4):
        q0, q1 = c[i], c[(i + 1) % 4]
        e = q1 - q0; nn = np.array([e[1], 0, -e[0]]); nn /= max(np.linalg.norm(nn), 1e-9)
        m.quad(mat, [P(q0, y - t), P(q1, y - t), P(q1, y), P(q0, y)], nn, [(0, 0), (np.linalg.norm(e), 0), (np.linalg.norm(e), t), (0, t)], col, .55)


def post(m, x, z, y0, y1, r, col):
    tube(m, "wood", np.array([x, y0, z]), np.array([x, y1, z]), r, r * .92, col, .55, 0.0, 6, True)


def jetty_span(T, at, d, path, wl, out_len):
    """where the walkway starts (just past the path edge) and ends (out_len metres beyond the waterline)"""
    at, d = np.asarray(at, float), np.asarray(d, float); d /= np.linalg.norm(d)
    P = np.asarray(path, float)
    s = np.arange(-20, 120, .5)
    pts = at + d * s[:, None]
    dp = np.min(np.hypot(pts[:, None, 0] - P[None, :, 0], pts[:, None, 1] - P[None, :, 1]), axis=1)
    hh = T.h(pts[:, 0], pts[:, 1])
    k_path = int(np.argmin(dp))
    s0 = next(float(s[i]) for i in range(k_path, len(s)) if dp[i] > 2.4)
    s_shore = next(float(s[i]) for i in range(len(s)) if s[i] > s0 and hh[i] < wl + .2)
    return at + d * s0, d, s_shore - s0 + out_len, s_shore - s0


def jetty(m, T, at, d, L, W, rng, wl):
    """boardwalk from the path over the shore meadow and out over the lake; the deck follows the ground on land
    (never below the water deck height), planks across, stringers and piles every 2.4 m, a low rail at the end"""
    at, d = np.asarray(at, float), np.asarray(d, float); d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    base = wl + .55
    ss = np.arange(0, L + .5, .5)
    g = np.array([float(T.h(*(at + d * t))) for t in ss])
    dy = np.maximum(base, g + .3)
    dy = np.array([dy[max(0, i - 4):i + 5].max() for i in range(len(dy))])          # no dips, gentle steps
    deck = lambda t: float(np.interp(t, ss, dy))
    s = 0.0
    while s < L:                                                           # deck planks across
        a, b = at + d * s - n * W / 2, at + d * s + n * W / 2
        w = rng.uniform(.17, .23)
        plank(m, a + d * w / 2, b + d * w / 2, w - .02, .05, deck(s + w / 2) + rng.uniform(-.01, .01), rng.choice(WOOD))
        s += w
    ks = np.arange(0, L + .01, 2.4)
    for side in (-1, 1):                                                   # stringers and piles
        for k0, k1 in zip(ks[:-1], ks[1:]):
            plank(m, at + d * k0 + n * side * (W / 2 - .2), at + d * k1 + n * side * (W / 2 - .2), .14, .2, min(deck(k0), deck(k1)) - .05, WOOD[3])
        for k in ks:
            p = at + d * k + n * side * (W / 2 - .1)
            post(m, p[0], p[1], min(float(T.h(*p)), wl - 1.5) - .3, deck(k) + (.95 if k > L - 3 else .1), .11, rng.choice(WOOD))
    for side in (-1, 1):                                                   # a low rail along the last 3 m
        e0, e1 = at + d * (L - 3) + n * side * (W / 2 - .1), at + d * L + n * side * (W / 2 - .1)
        plank(m, e0, e1, .09, .07, deck(L) + .9, WOOD[1])
    e = at + d * L
    plank(m, e - n * W / 2, e + n * W / 2, .09, .07, deck(L) + .9, WOOD[1])


def railing(m, T, pts, side_sign, rng, every=2.4):
    """posts + 2 rails beside the path polyline, offset to one side"""
    P = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    prev = None
    for t in np.arange(0, s[-1], every):
        i = min(np.searchsorted(s, t) - 1, len(P) - 2); i = max(i, 0)
        f = (t - s[i]) / max(s[i + 1] - s[i], 1e-9)
        p = P[i] * (1 - f) + P[i + 1] * f
        d = P[i + 1] - P[i]; d /= max(np.linalg.norm(d), 1e-9)
        q = p + np.array([-d[1], d[0]]) * 1.75 * side_sign
        y = float(T.h(*q))
        post(m, q[0], q[1], y - .3, y + 1.05, .065, rng.choice(WOOD))
        if prev is not None:
            for hh in (.55, 1.0):
                a = np.array([prev[0], prev[2] + hh, prev[1]]); b = np.array([q[0], y + hh, q[1]])
                tube(m, "wood", a, b, .035, .035, rng.choice(WOOD), .55, 0.0, 5, False)
        prev = (q[0], q[1], y)


def stairs(m, T, pts, path_h, rng):
    """wooden steps on the stretches where the path climbs faster than 13 %"""
    P = np.asarray(pts, float); ph = np.asarray(path_h, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    g = np.gradient(ph, s)
    n_steps = 0
    i = 0
    while i < len(P) - 1:
        if abs(g[i]) < .075:
            i += 1
            continue
        j = i
        while j < len(P) - 1 and abs(g[j]) >= .06:
            j += 1
        t = s[i]
        while t < s[j]:
            k = min(max(np.searchsorted(s, t) - 1, 0), len(P) - 2)
            f = (t - s[k]) / max(s[k + 1] - s[k], 1e-9)
            p = P[k] * (1 - f) + P[k + 1] * f
            d = P[k + 1] - P[k]; d /= max(np.linalg.norm(d), 1e-9)
            n = np.array([-d[1], d[0]])
            y = float(np.interp(t, s, ph)) + .08
            plank(m, p - n * .9, p + n * .9, .3, .12, y, rng.choice(WOOD))
            n_steps += 1
            t += min(.42, .17 / max(abs(g[k]), .075))
        i = j + 1
    return n_steps


def bench(m, x, z, y, yaw, rng):
    c, s = math.cos(yaw), math.sin(yaw)
    d, n = np.array([c, s]), np.array([-s, c])
    p = np.array([x, z])
    plank(m, p - d * .9, p + d * .9, .38, .06, y + .45, WOOD[2])
    for k in (-.75, .75):
        for o in (-.15, .15):
            q = p + d * k + n * o
            post(m, q[0], q[1], y - .2, y + .45, .04, WOOD[3])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("VK_*.glb"):
        f.unlink()
    T = Terrain(); M = T.m; rng = random.Random(4)
    info = {}
    def save(name, m):
        w = E.GLBWriter(); w.mesh(name, m.prims()); w.write(OUT / f"{name}.glb"); info[name] = m.ntris()
    path = np.asarray(M["path"])
    spans = []
    for k, j in enumerate(M["jetties"]):
        at, d, L, land = jetty_span(T, j["at"], j["dir"], path, M["wl"], (22, 16)[k % 2])
        m = K.Mesh(); jetty(m, T, at, d, L, j["W"], rng, M["wl"]); save(f"VK_jetty{k}", m)
        spans.append(dict(at=[round(float(a), 2) for a in at], dir=[round(float(a), 4) for a in d], L=round(float(L), 2), land=round(float(land), 2), W=j["W"]))
    (V / "jetties.json").write_text(json.dumps(spans, indent=1))
    m = K.Mesh()
    railing(m, T, path[60:], +1, rng)                                      # downhill (lake) side, from the slope down
    save("VK_railing", m)
    n = 0                                                                  # stairs: read as a railway in Unreal, left out
    m = K.Mesh()
    for x, z, yaw in ((-215, 186, 0.1), (5, 218, -0.15)):
        bench(m, x, z, float(T.h(x, z)), yaw, rng)
    save("VK_benches", m)
    (V / "kit.json").write_text(json.dumps(info, indent=1))
    print(f"[valley-kit] {info}; {n} stair steps")


if __name__ == "__main__":
    main()
