"""Petrol / CNG stations on the real OSM fuel plots (amenity=fuel), with FICTIONAL brands (petrol_textures.py).

Each plot gets: concrete forecourt, canopy on columns (brand fascia, LED panels underneath), fuel islands with pumps,
hoses, bollards, extinguishers and sand buckets, a price totem facing the traffic, a mart / tuck shop at the back, an
air & water point and safety signs. Everything is laid out from the plot and the nearest road (the canopy and islands
run along the road, the totem stands at the road edge).

  tools/.venv/bin/python tools/hero/petrol_station.py      -> build/hero/petrol/PS_<n>.glb + layout.json
"""
import json
import math
import random
import sys
from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import nearest_points, unary_union

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
import common as C  # noqa: E402
from export_for_unreal import GLBWriter  # noqa: E402
import kit as K  # noqa: E402
from petrol_textures import BR, REG, S as AS  # noqa: E402

OUT = ROOT / "build/hero/petrol"
L_ = K.lin
UP = np.array([0.0, 1.0, 0.0])
ROADS = {"trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "primary_link", "secondary_link", "trunk_link"}


def to_world(district):
    w = json.loads((ROOT / "build/unreal/world.json").read_text())
    D = json.loads((ROOT / "build/unreal/world.json.deltas.json").read_text())["delta"][district]
    ox, oz = w["origin"]["east"], w["origin"]["south"]; g = C.Grid(C.load_config())

    def f(geom):
        out = []
        for p in geom:
            e, n = g.en(p["lon"], p["lat"]); out.append((e - ox + D[0], -n - oz + D[1]))
        return out
    return f


def plots():
    """unique fuel plots with their nearest road and the OSM buildings standing on them"""
    out, seen = [], set()
    for district in ("saddar", "clifton", "mazar", "seaview", "airport"):
        p = ROOT / "data/osm" / f"karachi-{district}.json"
        if not p.exists():
            continue
        els = json.loads(p.read_text())["elements"]
        W = to_world(district)
        roads = [LineString(W(e["geometry"])) for e in els if e["type"] == "way" and "geometry" in e and e.get("tags", {}).get("highway") in ROADS]
        blds = [Polygon(W(e["geometry"])).buffer(0) for e in els if e["type"] == "way" and "geometry" in e and "building" in e.get("tags", {}) and len(e["geometry"]) > 3]
        for e in els:
            t = e.get("tags", {})
            if t.get("amenity") != "fuel" or e["type"] != "way" or "geometry" not in e or e["id"] in seen or len(e["geometry"]) < 4:
                continue
            seen.add(e["id"])
            poly = Polygon(W(e["geometry"])).buffer(0)
            if poly.area < 150 or not roads:
                continue
            road = min(roads, key=lambda r: r.distance(poly))
            cng = "cng" in (t.get("name", "") + t.get("fuel:cng", "")).lower()
            out.append(dict(id=e["id"], district=district, poly=poly, road=road, cng=cng,
                            blds=[b for b in blds if b.intersects(poly) and b.intersection(poly).area > .4 * b.area]))
    return out


class St:
    """one station in a local frame: u along the road, w towards the road, v up (metres); mesh x east, z south"""

    def __init__(self, m, o, t, n, seed):
        self.m, self.o, self.seed = m, np.array([o[0], 0.0, o[1]]), seed
        self.U, self.W = np.array([t[0], 0.0, t[1]]), np.array([n[0], 0.0, n[1]])

    def P(self, u, v, w):
        return self.o + self.U * u + UP * v + self.W * w

    def quad(self, mat, pts, nrm, uv, col=(1, 1, 1), a=1.0):
        self.m.quad(mat, [self.P(*p) for p in pts], nrm, uv, col, a, self.seed)

    def box(self, mat, u0, u1, v0, v1, w0, w1, col=(1, 1, 1), a=1.0, atlas=None, top=True, bottom=False):
        """atlas: {face: region} with faces '+w' '-w' '+u' '-u' in the petrol atlas; other faces tile in metres"""
        U, W = self.U, self.W
        atlas = atlas or {}
        F = {"+w": ([(u0, v0, w1), (u1, v0, w1), (u1, v1, w1), (u0, v1, w1)], W, (u0, u1)),
             "-w": ([(u1, v0, w0), (u0, v0, w0), (u0, v1, w0), (u1, v1, w0)], -W, (u1, u0)),
             "+u": ([(u1, v0, w1), (u1, v0, w0), (u1, v1, w0), (u1, v1, w1)], U, (w1, w0)),
             "-u": ([(u0, v0, w0), (u0, v0, w1), (u0, v1, w1), (u0, v1, w0)], -U, (w0, w1))}
        for k, (pts, n, (s0, s1)) in F.items():
            if k in atlas:
                e = .004 * n                                     # a hair proud of the box face
                self.sign(atlas[k], (pts[0][0] + e @ U, pts[0][2] + e @ W), (pts[1][0] + e @ U, pts[1][2] + e @ W), v0, v1, n)
            else:
                self.quad(mat, pts, n, [(s0, -v0), (s1, -v0), (s1, -v1), (s0, -v1)], col, a)
        if top:
            self.quad(mat, [(u0, v1, w1), (u1, v1, w1), (u1, v1, w0), (u0, v1, w0)], UP, [(u0, w1), (u1, w1), (u1, w0), (u0, w0)], col, a * .8)
        if bottom:
            self.quad(mat, [(u0, v0, w0), (u1, v0, w0), (u1, v0, w1), (u0, v0, w1)], -UP, [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, a)

    def sign(self, reg, a, b, v0, v1, normal):
        """atlas picture on a vertical face between local points a, b = (u, w), seen from the 'normal' side the right way round"""
        A, B = self.P(a[0], 0, a[1]), self.P(b[0], 0, b[1])
        if (B - A) @ np.cross(UP, normal) < 0:                # left-to-right as seen by someone facing the sign
            a, b = b, a
        self.quad("petrol", [(a[0], v0, a[1]), (b[0], v0, b[1]), (b[0], v1, b[1]), (a[0], v1, a[1])], normal, auv(reg))

    def tube(self, mat, a, b, r, col, k=8, cap=True):
        K.tube(self.m, mat, self.P(*a), self.P(*b), r, r, col, .8, self.seed, k, cap)


def auv(reg, frac=(0.0, 1.0)):
    """atlas region -> quad uv (BL, BR, TR, TL); frac picks a horizontal part of the region"""
    x0, y0, x1, y1 = reg
    a, b = x0 + (x1 - x0) * frac[0], x0 + (x1 - x0) * frac[1]
    e = 2
    return [((a + e) / AS, (y1 - e) / AS), ((b - e) / AS, (y1 - e) / AS), ((b - e) / AS, (y0 + e) / AS), ((a + e) / AS, (y0 + e) / AS)]


def fascia(s, br, a, b, v0, v1, normal):
    """canopy fascia between local points a, b = (u, w): the 8 m brand strip repeated along it"""
    reg = REG["fascia_" + br]
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(1, round(L / 8.0))
    for i in range(n):
        p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
        q = (a[0] + (b[0] - a[0]) * (i + 1) / n, a[1] + (b[1] - a[1]) * (i + 1) / n)
        s.sign(reg, p, q, v0, v1, normal)


def station(m, plot, O, k):
    r = random.Random(plot["id"])
    poly, road = plot["poly"], plot["road"]
    c = poly.centroid
    pr = nearest_points(road, c)[0]
    # road direction near the plot, and the side the road is on
    d = road.project(pr)
    a_, b_ = road.interpolate(max(0, d - 5)), road.interpolate(min(road.length, d + 5))
    t = np.array([b_.x - a_.x, b_.y - a_.y]); t /= np.linalg.norm(t) + 1e-9
    n = np.array([-t[1], t[0]])
    if (pr.x - c.x) * n[0] + (pr.y - c.y) * n[1] < 0:
        n = -n
    # plot extent in the local frame (rectangle that fits inside, shrunk a bit)
    xs = [((x - c.x) * t[0] + (y - c.y) * t[1], (x - c.x) * n[0] + (y - c.y) * n[1]) for x, y in poly.exterior.coords]
    umin, umax = min(p[0] for p in xs), max(p[0] for p in xs)
    wmin, wmax = min(p[1] for p in xs), max(p[1] for p in xs)
    br = "z" if plot["cng"] else r.choice("rz")
    B = BR[br]
    s = St(m, (c.x - O[0], c.y - O[1]), t, n, k + .5)
    # forecourt: the plot itself, 4 cm proud of the map ground
    ring = [(x - O[0], y - O[1]) for x, y in poly.buffer(-.2).exterior.coords[:-1]]
    tri = earcut.triangulate_float32(np.array(ring, np.float32), np.array([len(ring)], np.uint32)).reshape(-1, 3)
    for i0, i1, i2 in tri:
        pts = [np.array([ring[i][0], .04, ring[i][1]]) for i in (i0, i1, i2)]
        m.tri("slabs", pts, UP, [(p[0], p[2]) for p in pts], L_(205, 200, 190), .5, k)
    W_, D_ = umax - umin, wmax - wmin
    uc = (umin + umax) / 2
    Lc = float(np.clip(W_ - 6, 9, 30))
    Dc = float(np.clip(D_ - 11, 7, 14))
    wc = float(np.clip(wmax - 4.5 - Dc / 2, wmin + Dc / 2 + 1, wmax - Dc / 2 - 1))
    cu0, cu1, cw0, cw1 = uc - Lc / 2, uc + Lc / 2, wc - Dc / 2, wc + Dc / 2
    H0, H1 = 5.4, 6.4
    white, steel = L_(236, 236, 232), L_(150, 152, 156)
    c1, c2 = L_(*B["c1"]), L_(*B["c2"])
    # canopy deck, underside with LED panels, fascia all round
    s.box("metal", cu0, cu1, H0 + .35, H1 - .05, cw0, cw1, steel, .6)
    s.quad("paint", [(cu0, H0 + .35, cw0), (cu1, H0 + .35, cw0), (cu1, H0 + .35, cw1), (cu0, H0 + .35, cw1)], -UP, [(cu0, cw0), (cu1, cw0), (cu1, cw1), (cu0, cw1)], white, .5)
    for uu in np.arange(cu0 + 1.6, cu1 - 1.0, 2.4):
        for ww in np.arange(cw0 + 1.5, cw1 - 1.0, 2.6):
            s.box("tubelight", uu - .5, uu + .5, H0 + .3, H0 + .35, ww - .25, ww + .25, (1, 1, 1), top=False, bottom=True)
    e = .03                                                       # fascia stands proud of the deck edge
    fascia(s, br, (cu0 - e, cw1 + e), (cu1 + e, cw1 + e), H0, H1, s.W)
    fascia(s, br, (cu0 - e, cw0 - e), (cu1 + e, cw0 - e), H0, H1, -s.W)
    fascia(s, br, (cu1 + e, cw0 - e), (cu1 + e, cw1 + e), H0, H1, s.U)
    fascia(s, br, (cu0 - e, cw0 - e), (cu0 - e, cw1 + e), H0, H1, -s.U)
    s.box("metal", cu0 - e, cu1 + e, H1, H1 + .06, cw0 - e, cw1 + e, steel, .6)        # cap over the fascia top
    s.quad("paint", [(cu0, H0, cw0), (cu1, H0, cw0), (cu1, H0, cw0 + .25), (cu0, H0, cw0 + .25)], -UP, [(0, 0)] * 4, c1)
    s.quad("paint", [(cu0, H0, cw1 - .25), (cu1, H0, cw1 - .25), (cu1, H0, cw1), (cu0, H0, cw1)], -UP, [(0, 0)] * 4, c1)
    # islands (along the road) with a column each and two pumps
    rows = [wc - Dc * .22, wc + Dc * .22] if Dc >= 10 else [wc]
    per = max(1, int(Lc // 8.5))
    for wr in rows:
        for i in range(per):
            ui = cu0 + Lc * (i + .5) / per
            s.box("concrete", ui - 2.3, ui + 2.3, 0, .2, wr - .65, wr + .65, L_(190, 186, 176), .5)
            for e_ in (-1, 1):                                       # yellow-black nose ends
                s.box("paint", ui + e_ * 2.3 - (.35 if e_ > 0 else 0), ui + e_ * 2.3 + (0 if e_ > 0 else .35), .2, .22, wr - .65, wr + .65, L_(240, 196, 30), .6)
                s.tube("paint", (ui + e_ * 2.0, .2, wr - .42), (ui + e_ * 2.0, 1.1, wr - .42), .07, L_(240, 196, 30))
                s.tube("paint", (ui + e_ * 2.0, .2, wr + .42), (ui + e_ * 2.0, 1.1, wr + .42), .07, L_(240, 196, 30))
            s.box("paint", ui - .3, ui + .3, .2, 1.4, wr - .3, wr + .3, c1, .5)                 # column: brand base
            s.box("metal", ui - .27, ui + .27, 1.4, H0 + .35, wr - .27, wr + .27, white, .4)
            s.sign(REG["safety"], (ui - .25, wr + .275), (ui + .25, wr + .275), 2.0, 2.5, s.W)
            for e_ in (-1, 1):                                       # pumps
                pu = ui + e_ * 1.25
                reg = REG["disp_" + br] if not plot["cng"] else REG["cng"]
                s.box("metal", pu - .5, pu + .5, .2, 1.05, wr - .24, wr + .24, L_(200, 202, 204), .5)
                s.box("metal", pu - .5, pu + .5, 1.05, 1.95, wr - .24, wr + .24, white, .5, atlas={"+w": reg, "-w": reg})
                s.box("paint", pu - .52, pu + .52, 1.95, 2.12, wr - .26, wr + .26, c1, .6)
                for side in (-1, 1):                                 # nozzles in holsters and hoses
                    for j in (-1, 1):
                        hu = pu + j * .3
                        s.box("rubber", hu - .05, hu + .05, .85, 1.0, wr + side * .24, wr + side * .3, (.03, .03, .03))
                        pts = [(hu, 1.9, wr + side * .2), (hu + j * .1, 1.5, wr + side * .42), (hu + j * .05, 1.0, wr + side * .4), (hu, .95, wr + side * .3)]
                        for p0, p1 in zip(pts[:-1], pts[1:]):
                            s.tube("rubber", p0, p1, .018, (.025, .025, .025), 5, False)
            if r.random() < .8:                                      # extinguisher trolley + sand buckets
                s.tube("paint", (ui + .55, .2, wr), (ui + .55, .9, wr), .12, L_(200, 20, 20))
                for j in range(3):
                    s.tube("paint", (ui - .5 - j * .32, .2, wr + .5), (ui - .5 - j * .32, .5, wr + .5), .13, L_(210, 30, 24))
    # price totem at the road edge, faces along the road (both ways)
    tu, tw = (umax - 2.2 if r.random() < .5 else umin + 2.2), wmax - 1.6
    s.box("concrete", tu - 1.0, tu + 1.0, 0, .6, tw - .45, tw + .45, L_(170, 166, 158), .5)
    reg = REG["totem_" + br]
    s.box("paint", tu - .32, tu + .32, .6, 6.6, tw - .84, tw + .84, c1, .6,
          atlas={"+u": reg, "-u": reg})
    s.box("paint", tu - .36, tu + .36, 6.6, 6.8, tw - .9, tw + .9, c2, .6)
    # mart / tuck shop at the back (or the side when the plot is shallow)
    mw = float(min(11.0, W_ - 4)); md = 5.5
    if wmin + md + 1.5 < cw0 - 3:
        mu, w0_ = uc + r.uniform(-1, 1) * max(0, (W_ - mw) / 2 - 2), wmin + 1.0
        s.box("wcream", mu - mw / 2, mu + mw / 2, 0, 3.6, w0_, w0_ + md, L_(242, 238, 228), .7)
        s.box("concrete", mu - mw / 2 - .3, mu + mw / 2 + .3, 3.6, 3.85, w0_ - .3, w0_ + md + .4, L_(200, 196, 188), .5)
        fw = w0_ + md + .01
        s.quad("glass", [(mu - mw / 2 + .5, .25, fw), (mu + mw / 2 - .5, .25, fw), (mu + mw / 2 - .5, 2.7, fw), (mu - mw / 2 + .5, 2.7, fw)], s.W, [(0, 0)] * 4)
        for uu in np.linspace(mu - mw / 2 + .5, mu + mw / 2 - .5, 5):
            s.box("metal", uu - .04, uu + .04, .25, 2.7, fw - .02, fw + .05, L_(40, 40, 42))
        s.box("metal", mu - mw / 2 + .5, mu + mw / 2 - .5, 2.68, 2.76, fw - .02, fw + .05, L_(40, 40, 42))
        sw = min(mw - 1.0, 6.0)
        s.sign(REG["mart_" + br], (mu - sw / 2, fw + .03), (mu + sw / 2, fw + .03), 2.85, 2.85 + sw / 4, s.W)
        s.box("metal", mu + mw / 2 - 1.6, mu + mw / 2 - .5, 2.9, 3.5, w0_ - .45, w0_, L_(225, 225, 220), .5)   # AC outdoor unit
        # air & water point beside the mart
        au = mu + mw / 2 + 1.4
        s.box("paint", au - .2, au + .2, 0, 1.3, w0_ + md - .2, w0_ + md + .2, L_(30, 90, 170))
        s.sign(REG["air"], (au - .3, w0_ + md + .21), (au + .3, w0_ + md + .21), 1.3, 1.6, s.W)
    return dict(id=plot["id"], brand=B["name"], cng=plot["cng"], canopy=[Lc, Dc],
                corridor=[[x, y] for x, y in poly.buffer(1.0).exterior.coords])


def usable(P):
    """only plots inside the map, and not in a chunk another saved hero area already cut (our cut would undo theirs)"""
    import shapely
    W = json.loads((ROOT / "build/unreal/world.json").read_text())
    taken = set()
    for f in (ROOT / "build/hero").glob("*/strip/strip.json"):
        if f.parent.parent.name != "petrol":
            taken |= {s_["name"] for s_ in json.loads(f.read_text())}
    out = []
    for p in P:
        hit = [Path(c["file"]).stem for c in W["chunks"] if "file" in c and shapely.box(c["east"], c["south"], c["east"] + 400, c["south"] + 400).intersects(p["poly"])]
        if not hit:
            print(f"skip fuel plot {p['id']} ({p['district']}): outside the map"); continue
        if taken & set(hit):
            print(f"skip fuel plot {p['id']} ({p['district']}): its chunk was cut by another hero area"); continue
        out.append(p)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    P = usable(plots())
    O = np.round(np.mean([[p["poly"].centroid.x, p["poly"].centroid.y] for p in P], 0))
    meshes, info, originals, corrs = [], [], [], []
    for k, p in enumerate(P):
        m = K.Mesh()
        info.append(station(m, p, O, k))
        name = f"PS_{k:02d}"
        w = GLBWriter(); w.mesh(name, m.prims()); w.write(OUT / f"{name}.glb"); meshes.append(name)
        originals += [[[float(x), float(y)] for x, y in b.exterior.coords] for b in p["blds"]]
        corrs.append(info[-1]["corridor"])
        print(f"{name}: {p['district']} {info[-1]['brand']}{' CNG' if p['cng'] else ''}, canopy {info[-1]['canopy'][0]:.0f} x {info[-1]['canopy'][1]:.0f} m, "
              f"{len(p['blds'])} map buildings on the plot, {m.ntris():,} tris")
    cams = []
    for k, p in enumerate(P):
        c = p["poly"].centroid; pr = nearest_points(p["road"], c)[0]
        v = np.array([pr.x - c.x, pr.y - c.y]); v /= np.linalg.norm(v) + 1e-9
        side = np.array([-v[1], v[0]])
        cams.append(dict(name=f"ps{k:02d}_street", pos=[c.x + v[0] * 26 + side[0] * 14, c.y + v[1] * 26 + side[1] * 14, 1.7], target=[c.x, c.y, 3.0], lens=20))
        cams.append(dict(name=f"ps{k:02d}_air", pos=[c.x + v[0] * 40 + side[0] * 25, c.y + v[1] * 40 + side[1] * 25, 30], target=[c.x, c.y, 2.0], lens=24))
    layout = dict(origin=O.tolist(), half=4, prefix="PS_", meshes=meshes, clear=originals, corridor=[], corridors=corrs, originals=originals,
                  lots=[], extras=[], instances=[], line=[list(map(float, info[0]["corridor"][0])), list(map(float, info[0]["corridor"][1]))],
                  no_collision=[], proxy_prefix="none", remove_setpieces=[], cams=cams, stations=info)
    (OUT / "layout.json").write_text(json.dumps(layout))
    print(len(meshes), "stations ->", OUT)


if __name__ == "__main__":
    main()
