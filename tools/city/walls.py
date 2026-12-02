"""Read the generic OSM city buildings back out of the Unreal chunk meshes (build/unreal/chunks) so they can be rebuilt
with real 3D facades (tools/city/rebuild.py). World coordinates are world.json metres: east, south; y = up.

Each wall quad of the 'facade' primitive becomes a Wall: bottom edge a -> b, heights y0..y1, outward normal, the facade
data the old shader used (family, seed, shop ground floor, door bay) and the wall tint. Walls of one building share
(chunk, seed, family). Footprints are rebuilt from the wall bottoms, so exposure can be tested against neighbours."""
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parents[2]
U = ROOT / "build" / "unreal"
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as E  # noqa: E402

FAMILIES = ["apartment", "stone", "block", "tower", "bungalow", "shop"]


@dataclass
class Wall:
    chunk: str
    a: np.ndarray            # (east, south) of the bottom-left corner seen from outside
    b: np.ndarray
    y0: float
    y1: float
    n: np.ndarray            # outward normal (east, south)
    u0: int                  # first window-bay index of this wall along the building ring
    bays: int
    fam: int
    seed: float
    shop: bool
    door: int                # door bay index on the ring (-1 = none)
    tint: tuple              # wall colour, linear 0..1
    bkey: tuple = None
    # filled by classify(): per wall, height above which the wall is free of neighbours, and road distance
    blocked_to: float = 0.0
    road: float = 99.0

    @property
    def L(self):
        return float(np.hypot(*(self.b - self.a)))


@dataclass
class Building:
    key: tuple
    walls: list = field(default_factory=list)
    poly: Polygon = None
    h: float = 0.0


def chunk_walls(c):
    """Walls (world coords) of one chunk entry of world.json."""
    j, blob = E.read_glb(U / c["file"])
    out = []
    for p in j["meshes"][0]["primitives"]:
        if j["materials"][p["material"]]["name"] != "facade":
            continue
        at = p["attributes"]
        P = E.accessor(j, blob, at["POSITION"]).reshape(-1, 4, 3).astype(np.float64)
        N = E.accessor(j, blob, at["NORMAL"]).reshape(-1, 4, 3).astype(np.float64)
        UV = E.accessor(j, blob, at["TEXCOORD_0"]).reshape(-1, 4, 2)
        F = E.accessor(j, blob, at["TEXCOORD_1"]).reshape(-1, 4, 2)
        C = E.accessor(j, blob, at["COLOR_0"]).reshape(-1, 4, 4)
        idx = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        # MeshBuilder.walls: corners 0 (a, y0) 1 (b, y0) 2 (b, y1) 3 (a, y1); winding may be flipped per quad but the
        # vertex order inside each group of 4 is kept, so corner roles hold
        assert len(idx) == 2 * len(P)
        for q in range(len(P)):
            pa, pb, pc = P[q, 0], P[q, 1], P[q, 2]
            a = np.array([pa[0] + c["east"], pa[2] + c["south"]])
            b = np.array([pb[0] + c["east"], pb[2] + c["south"]])
            n = np.array([N[q, 0, 0], N[q, 0, 2]])
            # wall direction must be such that the outside is on the right of a->b in (east, south)
            d = b - a
            if d[0] * n[1] - d[1] * n[0] > 0:
                a, b = b, a
            f1 = F[q, 0]
            fam = int(np.floor(f1[0] + 5e-4))
            seed = float(f1[0] - fam)
            door = int(np.floor((f1[1] + 5e-4) / 8.0)) - 1
            gfam = int(round((f1[1] + 5e-4) % 8.0 - 1.0))
            u0 = int(round(min(UV[q, :, 0])))
            bays = max(1, int(round(abs(UV[q, 1, 0] - UV[q, 0, 0]))))
            out.append(Wall(Path(c["file"]).stem, a, b, float(pa[1]), float(pc[1]), n / (np.linalg.norm(n) + 1e-9), u0, bays, fam, round(seed, 5),
                            gfam == 5, door, tuple(float(v) for v in C[q, 0, :3])))
    return out


def load(world=None, chunks=None):
    world = world or json.loads((U / "world.json").read_text())
    items = [c for c in world["chunks"] if "file" in c and (chunks is None or Path(c["file"]).stem in chunks)]
    B = {}
    for c in items:
        for w in chunk_walls(c):
            w.bkey = (w.chunk, w.seed, w.fam, w.tint)
            B.setdefault(w.bkey, Building(w.bkey)).walls.append(w)
    for b in B.values():
        segs = [LineString([tuple(w.a), tuple(w.b)]) for w in b.walls if w.y0 < 0.5]
        polys = list(polygonize(unary_union(segs))) if segs else []
        b.poly = unary_union(polys) if polys else shapely.convex_hull(shapely.MultiPoint([tuple(w.a) for w in b.walls]))
        b.h = max(w.y1 for w in b.walls)
    return B


def road_geoms(world, chunks=None):
    """Asphalt triangles of the chunks (world coords) as one geometry: the streets the buildings face."""
    tris = []
    for c in world["chunks"]:
        if "file" not in c or (chunks is not None and Path(c["file"]).stem not in chunks):
            continue
        j, blob = E.read_glb(U / c["file"])
        for p in j["meshes"][0]["primitives"]:
            if j["materials"][p["material"]]["name"] != "asphalt":
                continue
            P = E.accessor(j, blob, p["attributes"]["POSITION"])
            I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
            Q = P[I][:, :, [0, 2]] + np.array([c["east"], c["south"]])
            tris.extend(shapely.polygons(Q))
    return shapely.STRtree(tris), tris


def sign_points(world, area=None):
    """centre (east, south, up) of every shop signboard of the old city (one quad each in build/unreal/signs)"""
    pts = []
    for s in world.get("signs", []):
        if area is not None and not (area[0] - 220 < s["east"] < area[2] + 20 and area[1] - 220 < s["south"] < area[3] + 20):
            continue
        j, blob = E.read_glb(U / s["file"])
        P = E.accessor(j, blob, j["meshes"][0]["primitives"][0]["attributes"]["POSITION"]).reshape(-1, 4, 3).mean(1)
        pts.extend(np.column_stack([P[:, 0] + s["east"], P[:, 2] + s["south"], P[:, 1]]).tolist())
    return np.array(pts).reshape(-1, 3)


def mark_signs(B, pts):
    """walls that carry old signboards: those are the real shop fronts"""
    if not len(pts):
        return
    W = [w for b in B.values() for w in b.walls]
    tree = shapely.STRtree([LineString([tuple(w.a), tuple(w.b)]) for w in W])
    for e, s, y in pts:
        if not 2.8 < y < 4.8:
            continue
        p = Point(e, s)
        i = tree.nearest(p)
        if i is not None and W[i].L > 0 and LineString([tuple(W[i].a), tuple(W[i].b)]).distance(p) < 0.6:
            W[i].signs = getattr(W[i], "signs", 0) + 1


def classify(B, roads=None):
    """For every wall: up to which height a neighbour covers it (party wall), and how far the street is."""
    blds = list(B.values())
    tree = shapely.STRtree([b.poly for b in blds])
    rtree, rtris = roads if roads else (None, None)
    for b in blds:
        for w in b.walls:
            d = w.b - w.a
            top = 0.0
            for t in (0.2, 0.5, 0.8):
                q = Point(*(w.a + d * t + w.n * 1.2))
                for i in tree.query(q):
                    o = blds[i]
                    if o is not b and o.poly.contains(q):
                        top = max(top, o.h)
            w.blocked_to = top
            if rtree is not None:
                mid = w.a + d * 0.5
                ray = LineString([tuple(mid + w.n * 0.3), tuple(mid + w.n * 30)])
                best = 99.0
                for i in rtree.query(ray):
                    g = rtris[i]
                    if g.intersects(ray):
                        best = min(best, Point(*mid).distance(g))
                w.road = best
    return B


if __name__ == "__main__":
    import time
    t0 = time.time()
    world = json.loads((U / "world.json").read_text())
    B = load(world)
    roads = road_geoms(world)
    classify(B, roads)
    W = [w for b in B.values() for w in b.walls]
    area = lambda ws: sum(w.L * (w.y1 - w.y0) for w in ws)
    party = [w for w in W if w.blocked_to >= w.y1 - .1]
    partial = [w for w in W if 0 < w.blocked_to < w.y1 - .1]
    street = [w for w in W if w.blocked_to < w.y1 - .1 and w.road < 12]
    print(f"{len(B):,} buildings, {len(W):,} walls in {time.time() - t0:.0f}s")
    print(f"wall area {area(W) / 1e6:.2f} km2: party {area(party) / area(W):.0%}, partly covered {area(partial) / area(W):.0%}, "
          f"street-facing (<12 m) {area(street) / area(W):.0%}")
    cells = sum(w.bays * max(1, round((w.y1 - max(w.y0, w.blocked_to)) / 3.2)) for w in W if w.blocked_to < w.y1 - .1)
    print(f"exposed bay-floor cells {cells:,}")
