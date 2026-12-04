"""Planting of the forest valley (tools/city/valley_terrain.py) after the owner's reference: green broadleaf woods
(TR_Neem A / B: real leaf geometry, NT_Tree A-C), a pink blossom grove on the far shore, meadows of green and golden
tall grass, ferns and bushes in the woods, small blue and pink flowers along the path, mossy rocks on the rocky slopes,
in the stream and on the shore, stumps and fallen logs. Dense in the scene round the lake, thinner further out.
-> build/city/valley/plants.json  {"items": [[key, x, z, y, yaw_rad, scale, look], ...]}  (valley-local metres)
   key = "<set>:<mesh>"  set TR (Hero/vegetation), NT (Hero/nature/Plants), NG (Hero/nature/Grass), VG (valley), FR (forest)
   look = "" | "pink" | "lush" | "gold" | "green" | "blue"   (material variant)
  tools/.venv/bin/python tools/city/valley_plant.py"""
import json
import math
import sys
from collections import Counter
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import valley_kit as VK  # noqa: E402
V = VK.V
GROVE = ((-175.0, -150.0), 125.0)                       # pink blossom grove on the north-west shore


def main():
    T = VK.Terrain(); M = T.m
    C = np.load(V / "core_col.npy").astype(np.float32) / 255
    H = T.H; step, half = T.step, T.half
    gz, gx = np.gradient(H, step)
    slope = 1 - 1 / np.sqrt(1 + gx ** 2 + gz ** 2)
    rng = np.random.default_rng(21)
    A = json.loads((V / "assets.json").read_text())
    vg = lambda role: [k for k, v in A.items() if v["role"] == role]
    path = np.asarray(M["path"]); stream = np.asarray(M["stream"])
    from scipy.spatial import cKDTree
    pt, st = cKDTree(path), cKDTree(stream)
    lake = M["lake"]
    J = json.loads((V / "jetties.json").read_text())

    def jetty_d(x, z):
        """distance to the nearest jetty centre line (boardwalks from the path out over the water)"""
        best = np.full(np.shape(x), 1e9)
        for j in J:
            a, d = np.asarray(j["at"]), np.asarray(j["dir"])
            t = np.clip((x - a[0]) * d[0] + (z - a[1]) * d[1], -2, j["L"])
            best = np.minimum(best, np.hypot(x - a[0] - d[0] * t, z - a[1] - d[1] * t))
        return best

    def sample(n, x0, x1, z0, z1):
        x = rng.uniform(x0, x1, n); z = rng.uniform(z0, z1, n)
        i = np.clip(((x + half) / step).astype(int), 0, H.shape[1] - 1); j = np.clip(((z + half) / step).astype(int), 0, H.shape[0] - 1)
        return x, z, i, j

    items, stat = [], Counter()
    def add(key, x, z, scale, look=""):
        y = float(T.h(x, z))
        items.append([key, round(float(x), 2), round(float(z), 2), round(y - .05, 3), round(float(rng.uniform(0, 2 * math.pi)), 3), round(float(scale), 3), look])
        stat[key.split(":")[1].rsplit("_", 1)[0] + (f"/{look}" if look else "")] += 1

    def lake_q(x, z):
        cx, cz = lake["c"]; c, s = math.cos(lake["rot"]), math.sin(lake["rot"])
        u, v = (x - cx) * c + (z - cz) * s, -(x - cx) * s + (z - cz) * c
        return np.hypot(u / lake["a"], v / lake["b"])

    N = 2_600_000
    x, z, i, j = sample(N, -half + 4, half - 4, -half + 4, half - 4)
    r = np.hypot(x - lake["c"][0], z - lake["c"][1])
    scene = 1 - np.clip((r - 520) / 420, 0, 1)                      # 1 near the lake, 0 at ~940 m
    rock, dirt, shore, forest = C[j, i, 0], C[j, i, 1], C[j, i, 2], C[j, i, 3]
    h = H[j, i]; sl = slope[j, i]
    dpath = pt.query(np.column_stack([x, z]))[0]
    dstream = st.query(np.column_stack([x, z]))[0]
    wet = h < M["wl"] + .35
    dj = jetty_d(x, z)
    open_ = (~wet) & (dpath > 2.6) & (dstream > 6.5) & (lake_q(x, z) > 1.02) & (dj > 2.4)
    mown = dj < 7                                                    # trodden strip beside the boardwalks: short grass only
    u = rng.random(N)
    area = (2 * half) ** 2 / N                                       # m2 per sample
    gd = np.hypot(x - GROVE[0][0], z - GROVE[0][1])
    grove = gd < GROVE[1] * (0.8 + 0.4 * rng.random(N))
    # trees: woods (forest floor), the grove, a few in the meadows; never on rock / steep slopes
    south_shore = (lake_q(x, z) < 1.5) & (z > lake["c"][1] - 20)              # keep the view from the path over the lake open
    can_tree = open_ & (rock < .35) & (sl < .2) & (dpath > 12) & ~south_shore & (dj > 14)
    clump = np.sin(x * .021 + 1.3) * np.cos(z * .017 - .4) + np.sin((x + z) * .031)      # woods in clumps, glades between
    p_tree = np.where(grove, area / 60, np.where(forest > .5, area / 45, np.where(scene < .6, area / 420, area / 1400)) * (clump > -.2)) * (.25 + .75 * scene)
    sel = can_tree & (u < p_tree)
    tx, tz = x[sel], z[sel]
    keep, taken = [], cKDTree(np.zeros((1, 2)) + 1e9)
    pts = []
    tree_tree = None
    for a, b in zip(tx, tz):                                         # keep crowns apart (3.5-6 m, irregular)
        if pts:
            Pp = np.array(pts[-500:])
            if np.min(np.hypot(Pp[:, 0] - a, Pp[:, 1] - b)) < rng.uniform(3.5, 6.0):
                continue
        pts.append((a, b))
    for a, b in pts:
        g = np.hypot(a - GROVE[0][0], b - GROVE[0][1]) < GROVE[1]
        if g:
            add(f"TR:TR_Neem_{'AB'[int(rng.integers(2))]}", a, b, rng.uniform(.85, 1.15), "pink")
        else:
            k = rng.random()
            if k < .55:
                add(f"TR:TR_Neem_{'AB'[int(rng.integers(2))]}", a, b, rng.uniform(.8, 1.25), "lush")
            else:
                add(f"NT:NT_Tree{'ABC'[int(rng.integers(3))]}", a, b, rng.uniform(.8, 1.3), "lush")
    tree_pts = np.array(pts) if pts else np.zeros((0, 2))
    # grass: green tall grass in the meadows, golden on the sunny slopes, thick along the path and the shore
    u2 = rng.random(N)
    near_edge = (dpath < 18) | (np.abs(h - M["wl"]) < 3)
    p_grass = np.where(forest > .5, area / 22, np.where(near_edge, area / 1.4, area / 4.5)) * (.12 + .88 * scene)
    sel = open_ & (rock < .45) & (u2 < p_grass)
    gold = (C[j, i, 3] < .5) & ((np.sin(x * .013 + z * .009) + np.cos(x * .007 - z * .017) > 1.1) | (sl > .16))
    shore_band = np.abs(h - M["wl"]) < 3
    for a, b, gl, mw, sb in zip(x[sel], z[sel], gold[sel], mown[sel], shore_band[sel]):
        kind = rng.random()
        if mw:
            mesh = "NT_GrassLawn" if kind < .7 else "NT_GrassMix"
        elif sb:                                                     # the shore: mostly mid-height, tall reeds in a few
            mesh = "NT_GrassTall" if kind < .3 else ("NT_GrassMix" if kind < .75 else "NT_GrassLawn")
        else:
            mesh = "NT_GrassTall" if kind < .45 else ("NT_GrassMix" if kind < .8 else "NT_GrassLawn")
        sc = rng.uniform(.75, 1.25) * (1.1 if mesh == "NT_GrassTall" else 1)
        add(f"NG:{mesh}", a, b, sc, "gold" if gl and rng.random() < .55 else "green")
    # lush green clumps (scanned) as the ground cover of the meadows near the scene
    u2b = rng.random(N)
    sel = open_ & (rock < .45) & (forest < .7) & (u2b < np.where(near_edge, area / 1.1, area / 2.6) * np.clip(scene * 1.4 - .3, 0, 1))
    for a, b in zip(x[sel], z[sel]):
        add(f"VG:{rng.choice(vg('grass'))}", a, b, rng.uniform(2.0, 3.6))
    # ferns and bushes in the woods and by the stream
    u3 = rng.random(N)
    sel = open_ & ~mown & (rock < .4) & (u3 < np.where(forest > .5, area / 14, np.where(dstream < 25, area / 10, area / 400)) * (.15 + .85 * scene))
    for a, b in zip(x[sel], z[sel]):
        add(f"VG:{rng.choice(vg('fern'))}", a, b, rng.uniform(.9, 1.8))
    u4 = rng.random(N)
    sel = open_ & (rock < .4) & (u4 < np.where(forest > .5, area / 60, area / 500) * (.2 + .8 * scene))
    for a, b in zip(x[sel], z[sel]):
        add(f"VG:{rng.choice(vg('bush'))}", a, b, rng.uniform(.8, 1.4))
    for a, b in zip(x[sel][::4], z[sel][::4]):
        add("NT:NT_Bush", a + rng.normal(0, 3), b + rng.normal(0, 3), rng.uniform(.7, 1.2))
    # flowers in patches along the path and in the meadows near the lake
    centres = np.column_stack([x[open_ & (dpath < 25) & (scene > .5)], z[open_ & (dpath < 25) & (scene > .5)]])
    centres = centres[rng.random(len(centres)) < 260 / max(len(centres), 1)]
    for c0 in centres:
        look = "blue" if rng.random() < .6 else ""
        for _ in range(int(rng.integers(8, 26))):
            q = c0 + rng.normal(0, 1.4, 2)
            if pt.query(q)[0] > 2.3:
                add(f"VG:{rng.choice(vg('flower'))}", q[0], q[1], rng.uniform(1.6, 2.6), look)
    # rocks: outcrops on the rocky slopes, boulders in the stream and on the shore, a few by the path
    u5 = rng.random(N)
    p_rock = np.where(rock > .5, area / 120, 0) + np.where(dstream < 9, area / 70, 0) + np.where(shore > .5, area / 160, 0) + area / 6000
    sel = (~wet | (dstream < 9)) & (u5 < p_rock * (.3 + .7 * scene)) & (dpath > 3)
    for a, b, rk in zip(x[sel], z[sel], rock[sel]):
        big = rk > .5 and rng.random() < .5
        add(f"VG:{rng.choice(vg('rock'))}", a, b, rng.uniform(1.2, 2.6) if big else rng.uniform(.5, 1.2))
    for _ in range(40):
        q = path[int(rng.integers(len(path)))] + rng.normal(0, 6, 2)
        if pt.query(q)[0] > 3:
            add("VG:VG_boulder_0", q[0], q[1], rng.uniform(.8, 1.5))
    # stumps and fallen logs in the woods
    if len(tree_pts):
        for q in tree_pts[rng.random(len(tree_pts)) < .02]:
            off = q + rng.normal(0, 3, 2)
            add("VG:VG_stump_0" if rng.random() < .6 else "FR:FR_log_0", off[0], off[1], rng.uniform(.8, 1.2))
    (V / "plants.json").write_text(json.dumps(dict(items=items, stats=dict(stat)), separators=(",", ":")))
    print(f"[valley-plant] {len(items):,} plants: {dict(sorted(stat.items(), key=lambda kv: -kv[1]))}")


if __name__ == "__main__":
    main()
