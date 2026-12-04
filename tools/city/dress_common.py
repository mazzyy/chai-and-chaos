"""Shared helpers for the street-dressing layer (tools/city/dress_*.py, plan in docs/city-roads-roadmap.md).
Everything is in world.json metres: east, south (y = up), the frame of the Unreal level (x100 = cm).

Outputs of the dressing scripts (all under build/city/dress/):
  meshes/<name>.glb    small kit pieces (tools/city/dress_kit.py). Mesh space like the facade units:
                       x = forward / out of the wall, y = up, z = along / sideways; pivot on the ground.
  <layer>.json         {"items": [[mesh, east, south, y, th, s_out, s_along, s_up, tint], ...]}
                       th: x axis points to (cos th, -sin th) in (east, south); tint: 0xRRGGBB sRGB (skin slot)
  overlay/<chunk>_<layer>.glb   flat overlays in chunk space (pivot = chunk north-west corner, like the map chunks)

Skipped everywhere: Clifton (other work), chunks replaced by hero streets, places of worship."""
import json
import math
import sys
import zlib
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "map"), str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "city")]
import build as BLD  # noqa: E402
import common as C  # noqa: E402
import export_for_unreal as E  # noqa: E402
import markings as MK  # noqa: E402
from meshkit import MeshBuilder  # noqa: E402
U = ROOT / "build" / "unreal"
OUT = ROOT / "build" / "city" / "dress"
SKIP_REGIONS = {"karachi-clifton"}
CS = 400.0
TARMAC = ((0.0845, 0.0905),)        # main 0.09 / minor 0.085
KERB_TOP = 0.26


def rng_for(*key):
    import random
    return random.Random(zlib.crc32(repr(key).encode()))


def h01(*key):
    return (zlib.crc32(repr(key).encode()) & 0xFFFFFF) / 0xFFFFFF


class World:
    """chunks in the level, their district shift, roads in world metres, skip rules"""

    def __init__(self):
        self.cfg = C.load_config()
        self.grid = C.Grid(self.cfg)
        self.w = json.loads((U / "world.json").read_text())
        oe, os_ = self.w["origin"]["east"], self.w["origin"]["south"]
        self.chunks = {}
        for c in self.w["chunks"]:
            if "file" not in c:
                continue
            c = dict(c)
            c["name"] = Path(c["file"]).stem
            c["de"] = c["east"] - (c["x"] * CS - oe)
            c["ds"] = c["south"] - (c["z"] * CS - os_)
            self.chunks[c["name"]] = c
        self.oe, self.os = oe, os_
        stripped = set()
        for f in (ROOT / "build" / "hero").glob("*/strip/strip.json"):
            stripped |= {s["name"] for s in json.loads(f.read_text()) if s.get("kind") == "chunks"}
        self.stripped = stripped
        self._roads = None

    def dressed(self, c):
        return c["name"] not in self.stripped and not (set(c.get("regions", [])) & SKIP_REGIONS)

    def to_world(self, c, e, n):
        """build-frame east/north -> world east/south, with the district shift of chunk c"""
        return e - self.oe + c["de"], -n - self.os + c["ds"]

    def geom_to_world(self, c, g):
        de, ds = c["de"] - self.oe, c["ds"] - self.os
        return shapely.transform(g, lambda xy: np.column_stack([xy[:, 0] + de, -xy[:, 1] + ds]))

    def roads(self):
        """[(line, highway, width, oneway)] in the build frame (east/north), all built regions"""
        if self._roads is None:
            out, seen = [], set()
            for prov, city, reg in C.iter_regions(self.cfg):
                if reg.get("status") == "build" and reg.get("detail", "full") == "full":
                    for r in BLD.load_region(C.OSM_DIR / f"{reg['id']}.json", self.grid, roads_only=False)["roads"].values():
                        k = (r[0].wkb, r[1])
                        if k not in seen:
                            seen.add(k)
                            out.append(r)
            self._roads = out
            self._rtree = shapely.STRtree([r[0] for r in out])
            self._junc = MK.junctions(out, BLD.FOOT)
            self._jtree = shapely.STRtree([p for p, _ in self._junc])
        return self._roads

    def chunk_roads(self, c, pad=30.0):
        """roads near chunk c, clipped to the chunk box + pad, in world metres: [(line, hw, w, oneway, idx)]"""
        R = self.roads()
        b = box(*self.grid.chunk_box_en(c["x"], c["z"])).buffer(pad, join_style="mitre")
        out = []
        for i in self._rtree.query(b):
            ln, hw, w, ow = R[i]
            g = ln.intersection(b)
            for part in getattr(g, "geoms", [g]):
                if part.geom_type == "LineString" and part.length > 0.5:
                    out.append((self.geom_to_world(c, part), hw, w, ow, int(i)))
        return out

    def chunk_junctions(self, c, pad=30.0):
        """[(point world, radius, arms)] road nodes with 3+ arms near chunk c; arms: [(hw, w, unit dir world)]"""
        self.roads()
        b = box(*self.grid.chunk_box_en(c["x"], c["z"])).buffer(pad, join_style="mitre")
        out = []
        for k in self._jtree.query(b):
            p, r = self._junc[k]
            arms = []
            for i in self._rtree.query(p.buffer(0.3)):
                ln, hw, w, ow = self._roads[i]
                if hw in BLD.FOOT or ln.distance(p) > 0.2:
                    continue
                d = ln.project(p)
                for s in (-1, 1):
                    q = d + s * 6.0
                    if 0 <= q <= ln.length:
                        a = ln.interpolate(q)
                        v = np.array([a.x - p.x, -(a.y - p.y)])        # world east / south direction
                        nv = np.linalg.norm(v)
                        if nv > 1e-6:
                            arms.append((hw, w, ow, v / nv))
            out.append((Point(*self.to_world(c, p.x, p.y)), r, arms))
        return out


def read_chunk(world, c):
    """surfaces of a map chunk in world metres: tarmac polygon, kerb faces [(a, b, outward n)], pavement top polygon"""
    j, blob = E.read_glb(U / c["file"])
    off = np.array([c["east"], c["south"]])
    tar, kerbs, side = [], [], []
    for p in j["meshes"][0]["primitives"]:
        mat = j["materials"][p["material"]]["name"]
        if mat not in ("asphalt", "concrete", "paving"):
            continue
        P = E.accessor(j, blob, p["attributes"]["POSITION"]).astype(np.float64)
        I = E.accessor(j, blob, p["indices"]).reshape(-1, 3)
        T = P[I]
        if mat == "asphalt":
            ok = (T[:, :, 1] >= TARMAC[0][0]).all(1) & (T[:, :, 1] <= TARMAC[0][1]).all(1)
            tris = T[ok][:, :, [0, 2]] + off
            if len(tris):
                tar.append(shapely.polygons(tris))
        elif mat == "paving":
            ok = (np.abs(T[:, :, 1] - KERB_TOP) < 0.004).all(1)
            tris = T[ok][:, :, [0, 2]] + off
            if len(tris):
                side.append(shapely.polygons(tris))
        else:                                                    # kerb faces: vertical quads 0 .. 0.26
            N = E.accessor(j, blob, p["attributes"]["NORMAL"]).astype(np.float64)[I].mean(1)
            vert = (np.abs(N[:, 1]) < 0.05) & (T[:, :, 1].max(1) <= KERB_TOP + 0.003) & (T[:, :, 1].min(1) >= -0.003) \
                & (T[:, :, 1].max(1) > KERB_TOP - 0.003)
            for t, n in zip(T[vert], N[vert]):
                lo = t[t[:, 1] < 0.003]
                if len(lo) >= 2:
                    a, b = lo[0][[0, 2]] + off, lo[1][[0, 2]] + off
                    if np.hypot(*(b - a)) > 0.05:
                        kerbs.append((a, b, n[[0, 2]] / max(np.hypot(n[0], n[2]), 1e-9)))
    T_ = shapely.union_all(np.concatenate(tar), grid_size=0.001) if tar else Polygon()
    S_ = shapely.union_all(np.concatenate(side), grid_size=0.001) if side else Polygon()
    if kerbs and not T_.is_empty:                                # only faces with tarmac in front of them are kerbs
        mid = np.array([(a + b) / 2 + n * 0.3 for a, b, n in kerbs])
        ok = shapely.contains_xy(T_, mid[:, 0], mid[:, 1])
        kerbs = [k for k, o in zip(kerbs, ok) if o]
    else:
        kerbs = []
    return T_, merge_kerbs(kerbs), S_


def merge_kerbs(kerbs):
    """join kerb face segments that share end points and face the same way into longer runs"""
    by = {}
    for a, b, n in kerbs:
        by.setdefault((round(a[0], 2), round(a[1], 2)), []).append((a, b, n))
    used, runs = set(), []
    for a, b, n in kerbs:
        k = (round(a[0], 2), round(a[1], 2), round(b[0], 2), round(b[1], 2))
        if k in used:
            continue
        used.add(k)
        pts, nn = [a, b], n
        while True:
            nxt = [s for s in by.get((round(pts[-1][0], 2), round(pts[-1][1], 2)), [])
                   if (round(s[0][0], 2), round(s[0][1], 2), round(s[1][0], 2), round(s[1][1], 2)) not in used and s[2] @ nn > 0.7]
            if not nxt:
                break
            s = nxt[0]
            used.add((round(s[0][0], 2), round(s[0][1], 2), round(s[1][0], 2), round(s[1][1], 2)))
            pts.append(s[1]); nn = s[2]
        runs.append(np.array(pts))
    return runs


def run_normal(run, road):
    """unit normals of a kerb run (world east/south) pointing towards the road polygon"""
    d = np.diff(run, axis=0)
    t = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    n = np.column_stack([-t[:, 1], t[:, 0]])
    mid = (run[:-1] + run[1:]) / 2
    probe = shapely.points(mid + n * 0.3)
    flip = ~shapely.contains(road, probe) if not road.is_empty else np.zeros(len(n), bool)
    n[flip] *= -1
    return n


def th_of(dir_es):
    """instance angle th for a forward direction given in world (east, south)"""
    return math.atan2(-dir_es[1], dir_es[0])


def item(mesh, e, s, y, fwd_es, so=1.0, sa=1.0, su=1.0, tint=0xFFFFFF):
    return [mesh, round(float(e), 3), round(float(s), 3), round(float(y), 3), round(th_of(fwd_es), 5),
            round(float(so), 4), round(float(sa), 4), round(float(su), 4), int(tint)]


def overlay_builder(c):
    """MeshBuilder in chunk space: pass geometry as (east, -south) so the builder's north is our -south"""
    return MeshBuilder((c["east"], -c["south"]))


def flip_s(g):
    return shapely.transform(g, lambda xy: np.column_stack([xy[:, 0], -xy[:, 1]]))


def write_overlay(mb, name, path):
    prims = []
    for mat, pr in sorted(mb.prims.items()):
        if not pr.n:
            continue
        pos, nrm, uv, col, idx, _ = pr.arrays()
        # overlay colours are written in sRGB (the same numbers as tools/map/build.py's tables); glTF COLOR_0 is linear,
        # like the chunks (meshkit.srgb). Without this, patches and pothole rims came out pale grey-white in Unreal.
        col = col.copy()
        col[:, :3] = np.round((col[:, :3] / 255.0) ** 2.2 * 255).astype(np.uint8)
        prims.append(dict(pos=pos, nrm=nrm, uv0=uv, col=col, idx=idx, material=(mat, {})))
    if not prims:
        return 0
    w = E.GLBWriter()
    w.mesh(name, prims)
    path.parent.mkdir(parents=True, exist_ok=True)
    w.write(path)
    return sum(len(p["idx"]) // 3 for p in prims)


def respect_zone(world):
    """places of worship (world metres), grown by 3 m: nothing is dressed on or right next to them"""
    import respect
    polys = [p for _, p in respect.footprints(world.w)]
    return unary_union([p.buffer(3.0) for p in polys]) if polys else Polygon()
