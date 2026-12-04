"""Forest valley outside the city (owner's reference, 4 Dec): a lake fed by a winding stream, rocky east slopes,
gentle west slope with a dirt path down to two jetties, enclosing hills and a rock spire to the north. 3 km north of
the last road tiles, so World Partition (1.2 km loading range) never loads it from the city.
World frame as everywhere: world.json metres east, south; y up. Valley centre CENTRE; local x = east, z = south.
Outputs (build/city/valley/):
  terrain/VT_<i>_<j>.glb   core 2 km at 2 m (8 x 8 tiles of 256 m), pivot = tile min corner (east, south)
  terrain/VR_<i>_<j>.glb   ring to 4 km at 16 m (hills, the spire), same pivot rule
     vertex colour: R rock, G dirt path, B wet mud shore, A forest floor (0 = meadow grass)
  water/VW_lake.glb, water/VW_stream.glb  (pivot = valley centre)
  valley.json              heights grid (core), lake, stream, path, zones, for the planting / kit scripts
  tools/.venv/bin/python tools/city/valley_terrain.py"""
import json
import math
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as E  # noqa: E402
OUT = ROOT / "build" / "city" / "valley"
CENTRE = (2400.0, -13600.0)
CORE, STEP = 1024.0, 2.0                 # half size, grid
RING, RSTEP = 4096.0, 16.0
WL = 14.0                                # lake water level (m above the city ground)
LAKE = dict(c=(0.0, 60.0), a=235.0, b=135.0, rot=math.radians(14))
STREAM = [(15, -65), (-10, -160), (30, -290), (5, -420), (-55, -520), (-40, -660), (20, -790), (-10, -940), (-80, -1080), (-60, -1250), (-130, -1420)]
PATH = [(-110, 1010), (-300, 820), (-430, 600), (-470, 430), (-380, 300), (-268, 205), (-170, 178), (-60, 196), (70, 205)]
JETTIES = [dict(at=(-150, 196), dir=(0.15, -1), L=34, W=2.6), dict(at=(40, 210), dir=(-0.1, -1), L=26, W=2.2)]


def fbm(n, seed, lo, hi, beta=1.8):
    """periodic band-limited 1/f noise on an n x n grid, 0..1"""
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((n, n)))
    fy = np.fft.fftfreq(n, 1 / n)[:, None]; fx = np.fft.rfftfreq(n, 1 / n)[None]
    k = np.hypot(fx, fy); k[0, 0] = 1
    f *= np.where((k >= lo) & (k <= hi), k ** (-beta), 0)
    v = np.fft.irfft2(f, (n, n))
    a, b = np.percentile(v, (1, 99))
    return np.clip((v - a) / (b - a), 0, 1)


def sm(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lake_d(x, z):
    """signed distance-like value to the lake ellipse (negative inside, metres)"""
    cx, cz = LAKE["c"]; c, s = math.cos(LAKE["rot"]), math.sin(LAKE["rot"])
    u, v = (x - cx) * c + (z - cz) * s, -(x - cx) * s + (z - cz) * c
    q = np.hypot(u / LAKE["a"], v / LAKE["b"])
    return (q - 1) * min(LAKE["a"], LAKE["b"]), q


def poly_dist(x, z, pts):
    """distance to a polyline and the arc parameter (0..1) of the closest point"""
    P = np.asarray(pts, float)
    best = np.full(x.shape, 1e9); tpar = np.zeros(x.shape)
    seg = np.hypot(*np.diff(P, axis=0).T); cum = np.concatenate([[0], np.cumsum(seg)])
    for i in range(len(P) - 1):
        a, b = P[i], P[i + 1]; d = b - a; L2 = d @ d
        t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / L2, 0, 1)
        dist = np.hypot(x - (a[0] + t * d[0]), z - (a[1] + t * d[1]))
        m = dist < best
        best[m] = dist[m]; tpar[m] = (cum[i] + t[m] * seg[i]) / cum[-1]
    return best, tpar


def smooth_line(pts, n=600):
    """Catmull-Rom through pts, resampled to n points"""
    P = np.asarray(pts, float); P = np.vstack([P[0], P, P[-1]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, 24, endpoint=False):
            t2, t3 = t * t, t * t * t
            out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    out = np.array(out)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(out, axis=0).T))])
    t = np.linspace(0, s[-1], n)
    return np.column_stack([np.interp(t, s, out[:, 0]), np.interp(t, s, out[:, 1])])


STREAM_S = smooth_line(STREAM, 700)
PATH_S = smooth_line(PATH, 500)


def height(x, z, N=None, noise=None):
    """terrain height (m) at local x, z (arrays), before the path is cut in"""
    d_l, q = lake_d(x, z)
    r = np.hypot(x, z)
    n1, n2, n3 = noise
    ds, ts = poly_dist(x, z, STREAM_S)
    north = sm(-z, 80, 500)
    h = WL + 1.2 + 16 * sm(d_l, 30, 520)
    h += (n1 - .5) * 12 * sm(d_l, 15, 200) + (n2 - .5) * 2.4
    # steep rocky east bank: a ridge that rises 40-60 m within ~200 m of the shore, broken by outcrops
    east = sm(x, 150, 330) * (1 - sm(z, 380, 700)) * (1 - north * .3)
    h += east * (40 + 26 * n3) + east * sm(n2, .62, .9) * 9
    # west hill and the hills that flank the stream valley to the north
    h += 26 * sm(-x, 230, 680) * (0.7 + .6 * n1)
    h += north * (44 + 30 * n1) * sm(ds, 35, 260)
    h = np.where(q < 1, WL - 6.5 * np.clip(1 - q ** 2, 0, 1) - .6, np.minimum(h, WL + 1.2 + (q - 1) * 150))   # bed and shore
    # stream channel: a narrow gully that steps down to the lake
    sz = WL + 0.4 + 24 * ts ** 1.4
    bank = sz + 0.9 + 0.22 * np.maximum(ds - 4.5, 0) ** 1.25
    h = np.where(ds < 60, np.minimum(h, np.where(ds < 4.5, sz - 1.3 + 0.3 * (ds / 4.5) ** 2, bank)), h)
    # ring: hills north / east / west, open to the south (the side facing the city)
    ang = np.arctan2(x, -z)                                                        # 0 = north
    closed = sm(np.cos(ang), -0.75, 0.2)
    h += closed * (70 + 90 * n1) * sm(r, 1150, 2400) * (1 - sm(r, 3300, 3950))
    # the spire
    px, pz = 260.0, -1950.0
    rp = np.hypot(x - px, z - pz)
    h += 300 * np.exp(-(rp / 210) ** 1.7) * (0.85 + 0.3 * n3) + 120 * np.exp(-(rp / 520) ** 2)
    h *= 1 - sm(r, 3600, RING)                                                     # back to the city ground at the rim
    h *= 1 - sm(z, 1060, 1500) * sm(np.cos(ang + math.pi), .2, .75)                 # south entrance: ramp down to the plain
    return np.maximum(h, 0.0), ds, sz, d_l


def path_cut(x, z, h, path_h):
    dp, tp = poly_dist(x, z, PATH_S)
    target = np.interp(tp, np.linspace(0, 1, len(path_h)), path_h)
    w = 1 - sm(dp, 1.8, 6.0)
    return h * (1 - w) + target * w, dp


def grid(half, step):
    n = int(2 * half / step) + 1
    v = np.linspace(-half, half, n)
    return np.meshgrid(v, v)                                                       # X[j, i] = x, Z[j, i] = z


def noise_on(X, Z, base_half):
    """sample three noise fields (made on a periodic 1024 grid spanning 2*base_half) at X, Z"""
    nf = [fbm(1024, s, lo, hi, b) for s, lo, hi, b in ((3, 1, 24, 1.9), (5, 20, 220, 1.2), (8, 2, 40, 1.6))]
    u = ((X + base_half) / (2 * base_half) * 1024) % 1024
    v = ((Z + base_half) / (2 * base_half) * 1024) % 1024
    i0, j0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i0, v - j0
    out = []
    for f in nf:
        a = f[j0 % 1024, i0 % 1024]; b = f[j0 % 1024, (i0 + 1) % 1024]; c = f[(j0 + 1) % 1024, i0 % 1024]; d = f[(j0 + 1) % 1024, (i0 + 1) % 1024]
        out.append((a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv)
    return out


def normals(H, step):
    gz, gx = np.gradient(H, step)
    n = np.dstack([-gx, np.ones_like(H), -gz])
    return n / np.linalg.norm(n, axis=2, keepdims=True)


def write_tiles(X, Z, H, COL, step, tile_cells, prefix, keep=None, skirt=0.0):
    nj, ni = H.shape
    N = normals(H, step)
    count = 0
    for tj in range(0, nj - 1, tile_cells):
        for ti in range(0, ni - 1, tile_cells):
            j1, i1 = min(tj + tile_cells, nj - 1), min(ti + tile_cells, ni - 1)
            if keep is not None and not keep(X[tj, ti], Z[tj, ti], X[j1, i1], Z[j1, i1]):
                continue
            xs, zs = X[tj:j1 + 1, ti:i1 + 1], Z[tj:j1 + 1, ti:i1 + 1]
            e0, s0 = CENTRE[0] + xs[0, 0], CENTRE[1] + zs[0, 0]
            P = np.column_stack([(xs - xs[0, 0]).ravel(), H[tj:j1 + 1, ti:i1 + 1].ravel(), (zs - zs[0, 0]).ravel()])
            Nn = N[tj:j1 + 1, ti:i1 + 1].reshape(-1, 3)
            C = COL[tj:j1 + 1, ti:i1 + 1].reshape(-1, 4)
            UV = np.column_stack([(CENTRE[0] + xs).ravel() % 4096, (CENTRE[1] + zs).ravel() % 4096])
            h_, w_ = xs.shape
            k = np.arange(h_ * w_).reshape(h_, w_)
            a, b, c, d = k[:-1, :-1].ravel(), k[:-1, 1:].ravel(), k[1:, :-1].ravel(), k[1:, 1:].ravel()
            I = np.column_stack([a, c, b, b, c, d]).reshape(-1, 3)
            if skirt:
                ring_idx = np.concatenate([k[0, :], k[:, -1], k[-1, ::-1], k[::-1, 0]])
                base = len(P)
                P = np.vstack([P, P[ring_idx] - [0, skirt, 0]]); Nn = np.vstack([Nn, Nn[ring_idx]]); C = np.vstack([C, C[ring_idx]]); UV = np.vstack([UV, UV[ring_idx]])
                m = len(ring_idx)
                for q in range(m - 1):
                    t0, t1 = ring_idx[q], ring_idx[q + 1]
                    I = np.vstack([I, [[t0, base + q, t1], [t1, base + q, base + q + 1]]])
            w = E.GLBWriter()
            name = f"{prefix}_{tj // tile_cells}_{ti // tile_cells}"
            w.mesh(name, [dict(pos=P.astype(np.float32), nrm=Nn.astype(np.float32), uv0=UV.astype(np.float32), col=C.astype(np.uint8),
                               idx=I.astype(np.uint32).ravel(), material=("vterrain", {}))])
            w.write(OUT / "terrain" / f"{name}.glb")
            count += 1
            yield name, e0, s0, len(I)


def main():
    (OUT / "terrain").mkdir(parents=True, exist_ok=True); (OUT / "water").mkdir(parents=True, exist_ok=True)
    for f in list((OUT / "terrain").glob("*.glb")) + list((OUT / "water").glob("*.glb")):
        f.unlink()
    X, Z = grid(CORE, STEP)
    nz = noise_on(X, Z, RING)
    H, ds, sz, d_l = height(X, Z, noise=nz)
    # path: heights along the smoothed line, eased so the grade never tops ~22 % (stairs where it is steep)
    j_ = np.clip(((PATH_S[:, 1] + CORE) / STEP).round().astype(int), 0, H.shape[0] - 1)
    i_ = np.clip(((PATH_S[:, 0] + CORE) / STEP).round().astype(int), 0, H.shape[1] - 1)
    ph = np.convolve(np.pad(H[j_, i_], 15, mode="edge"), np.ones(31) / 31, "valid")
    ph = np.maximum(ph, WL + .6)
    H, dp = path_cut(X, Z, H, ph)
    N = normals(H, STEP)
    slope = 1 - N[:, :, 1]
    n1, n2, n3 = nz
    rock = sm(slope, .09, .2) + sm(H - WL, 45, 80) * .4 + (n2 > .8) * sm(slope, .04, .1)
    dirt = 1 - sm(dp, 1.2, 2.6)
    shore = (1 - sm(np.abs(H - WL), .4, 1.6)) * (1 - sm(np.minimum(np.abs(d_l), ds), 4, 16))
    forest = sm(n1 * .7 + n3 * .3, .42, .6) * (1 - sm(-d_l, -40, -10) * 0) * sm(d_l, 25, 70) * (1 - sm(dp, 3, 12) * 0 + 0) * sm(dp, 4, 14)
    COL = np.dstack([np.clip(rock, 0, 1), np.clip(dirt, 0, 1), np.clip(shore, 0, 1), np.clip(forest, 0, 1) * (1 - np.clip(rock, 0, 1))]) * 255
    tiles = list(write_tiles(X, Z, H, COL, STEP, 128, "VT", skirt=3.0))
    # ring (16 m), only tiles outside the core
    XR, ZR = grid(RING, RSTEP)
    nzr = noise_on(XR, ZR, RING)
    HR, _, _, _ = height(XR, ZR, noise=nzr)
    NR = normals(HR, RSTEP)
    sr = 1 - NR[:, :, 1]
    CR = np.dstack([np.clip(sm(sr, .14, .3) + sm(HR - WL, 40, 120), 0, 1), np.zeros_like(HR), np.zeros_like(HR),
                    sm(nzr[0], .45, .62) * (1 - sm(sr, .2, .35))]) * 255
    keep = lambda x0, z0, x1, z1: not (x0 >= -CORE - 1 and x1 <= CORE + 1 and z0 >= -CORE - 1 and z1 <= CORE + 1)
    ring = list(write_tiles(XR, ZR, HR, CR, RSTEP, 64, "VR", keep=keep))
    # water: lake = ellipse polygon slightly bigger than the shore; stream = strip along the channel at its surface
    t = np.linspace(0, 2 * math.pi, 96, endpoint=False)
    cx, cz = LAKE["c"]; c, s = math.cos(LAKE["rot"]), math.sin(LAKE["rot"])
    u, v = (LAKE["a"] + 14) * np.cos(t), (LAKE["b"] + 14) * np.sin(t)
    ring_pts = np.column_stack([cx + u * c - v * s, cz + u * s + v * c])
    P = np.vstack([[cx, WL, cz], np.column_stack([ring_pts[:, 0], np.full(len(t), WL), ring_pts[:, 1]])])
    I = np.array([[0, 1 + (k + 1) % len(t), 1 + k] for k in range(len(t))])
    w = E.GLBWriter()
    w.mesh("VW_lake", [dict(pos=P.astype(np.float32), nrm=np.tile([0, 1.0, 0], (len(P), 1)).astype(np.float32), uv0=(P[:, [0, 2]] / 20).astype(np.float32),
                            idx=I.astype(np.uint32).ravel(), material=("water", {}))])
    w.write(OUT / "water" / "VW_lake.glb")
    S = STREAM_S
    tt = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(S, axis=0).T))]); tt /= tt[-1]
    zsurf = WL + 0.4 + 24 * tt ** 1.4 - 0.55
    d = np.gradient(S, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); nrm2 = np.column_stack([-d[:, 1], d[:, 0]])
    Wd = 6.5
    L_, R_ = S + nrm2 * Wd, S - nrm2 * Wd
    P2 = np.empty((2 * len(S), 3)); P2[0::2] = np.column_stack([L_[:, 0], zsurf, L_[:, 1]]); P2[1::2] = np.column_stack([R_[:, 0], zsurf, R_[:, 1]])
    kk = np.arange(len(S) - 1) * 2
    I2 = np.concatenate([np.column_stack([kk, kk + 2, kk + 1]), np.column_stack([kk + 1, kk + 2, kk + 3])])
    w = E.GLBWriter()
    w.mesh("VW_stream", [dict(pos=P2.astype(np.float32), nrm=np.tile([0, 1.0, 0], (len(P2), 1)).astype(np.float32), uv0=(P2[:, [0, 2]] / 20).astype(np.float32),
                              idx=I2.astype(np.uint32).ravel(), material=("water", {}))])
    w.write(OUT / "water" / "VW_stream.glb")
    np.save(OUT / "core_h.npy", H.astype(np.float32))
    np.save(OUT / "core_col.npy", COL.astype(np.uint8))
    meta = dict(centre=CENTRE, core=CORE, step=STEP, wl=WL, lake=LAKE, stream=S.round(2).tolist(), path=PATH_S.round(2).tolist(), path_h=ph.round(3).tolist(),
                jetties=JETTIES, tiles=[dict(name=n, east=e, south=s_, tris=k) for n, e, s_, k in tiles + ring],
                water=[dict(name="VW_lake", east=CENTRE[0], south=CENTRE[1]), dict(name="VW_stream", east=CENTRE[0], south=CENTRE[1])])
    (OUT / "valley.json").write_text(json.dumps(meta))
    print(f"[valley] core {len(tiles)} tiles ({sum(k for *_, k in tiles):,} tris), ring {len(ring)} tiles ({sum(k for *_, k in ring):,} tris); "
          f"height core {H.min():.1f}..{H.max():.1f} m, ring max {HR.max():.0f} m; rock {np.mean(COL[..., 0] > 128):.0%}, forest floor {np.mean(COL[..., 3] > 128):.0%}")


if __name__ == "__main__":
    main()
