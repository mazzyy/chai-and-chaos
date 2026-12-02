"""Build game-ready GLB chunks from cached OSM data, all in one national grid.

Usage:
  tools/.venv/bin/python tools/map/build.py                 # every region with status "build"
  tools/.venv/bin/python tools/map/build.py --preview       # also write a top-down PNG per city

Output (assets/game/world/):
  chunks/<cx>_<cz>.glb   200 m detail chunks (buildings, roads, ground, trees) for "full" regions
  tiles/<tx>_<tz>.glb    1600 m base tiles per city (sea/water + main roads outside full regions)
  manifest.json          chunk/tile index, region list, grid definition

Everything shares one grid, so new regions (other cities, provinces) slot in next to the
existing ones; overlapping regions are de-duplicated by OSM id.
"""
import argparse
import json
import math
import os
import random
import re
import shutil
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, polygonize, unary_union
from shapely.strtree import STRtree

import setpieces as SETP
from common import OSM_DIR, OUT_DIR, ROOT, Grid, iter_regions, load_config
from lod import LodBuilder, write_tile
from meshkit import BAY_W, FLOOR_H, MeshBuilder, polygons, srgb

TILE = 1600  # base tile size (m)
# typical linear colour of each textured material, for the low-detail (far) city
LOD_MAT = {"grass": srgb((112, 132, 84)), "sand": srgb((206, 188, 152)), "dirt": srgb((150, 132, 108)),
           "asphalt": srgb((92, 92, 95)), "concrete": srgb((172, 170, 165)), "paving": srgb((185, 178, 166)),
           "gravel": srgb((150, 145, 138)), "roof": srgb((176, 168, 156)), "facade": srgb((214, 208, 198))}


def lod_col(mat, tint_lin):
    """Far colour: the material's typical colour, shifted by the tint's hue (not darkened by it)."""
    m = max(tint_lin) or 1
    return tuple(int(a * b / m) for a, b in zip(LOD_MAT[mat], tint_lin))

# ---------------------------------------------------------------- surfaces
# Textured materials are tinted by vertex colour (white = texture as-is). The viewer swaps
# each named material for a PBR material with CC0 textures (assets/game/textures).
def tint(c):
    return srgb(c)


# area classes: name -> (layer height, tint, material, metres per texture repeat)
AREAS = {
    "airfield": (0.015, (196, 184, 130), "grass", 6), "scrub": (0.02, (176, 170, 120), "grass", 5),
    "mangrove": (0.025, (110, 140, 96), "grass", 5), "cemetery": (0.03, (235, 225, 205), "dirt", 8),
    "sand": (0.035, (255, 250, 240), "sand", 7), "grass": (0.04, (205, 210, 160), "grass", 5),
    "park": (0.045, (178, 200, 140), "grass", 5), "pitch": (0.05, (160, 205, 120), "grass", 4),
    "parking": (0.055, (175, 175, 178), "asphalt", 6), "apron": (0.06, (215, 214, 208), "concrete", 8),
    "plaza": (0.065, (238, 232, 222), "paving", 3.9),
}
T = {
    "asphalt_main": tint((118, 118, 122)), "asphalt": tint((136, 134, 132)), "footway": tint((228, 222, 210)),
    "sidewalk": tint((244, 240, 232)), "curb": tint((210, 208, 204)), "runway": tint((108, 108, 112)),
    "taxiway": tint((140, 140, 142)), "marking": tint((236, 236, 228)), "marking_y": tint((232, 190, 60)),
    "rail": tint((205, 195, 185)), "water": tint((44, 92, 120)), "white": (255, 255, 255),
}
# Karachi walls: sun-bleached beige / cream concrete, the odd pastel
WALLS = [tint(c) for c in [(222, 196, 156), (206, 182, 144), (232, 214, 180), (196, 172, 136), (238, 226, 200),
                           (216, 190, 150), (204, 190, 168), (228, 206, 172), (206, 212, 186), (196, 206, 214),
                           (228, 194, 172), (186, 164, 132), (214, 200, 176), (200, 178, 150)]]
HOUSE_WALLS = [tint(c) for c in [(244, 240, 230), (236, 226, 206), (230, 214, 186), (222, 224, 214), (234, 212, 190)]]
ROOFS = [tint(c) for c in [(206, 192, 168), (190, 178, 158), (176, 166, 150), (214, 204, 186), (168, 156, 138), (198, 184, 160)]]
TANKS = [0] * 6 + [1] * 2 + [2] * 2  # viewer palette: black Dura, blue, white
AWNINGS = [tint(c) for c in [(46, 110, 76), (40, 80, 140), (170, 50, 44), (210, 170, 70), (120, 120, 120), (190, 186, 176)]]

FAMILY = {"apartment": 0, "stone": 1, "block": 2, "tower": 3, "bungalow": 4, "shop": 5}  # = textures.py order
HOUSES = {"house", "detached", "semidetached_house", "bungalow", "villa", "terrace"}
LOOK_DEFAULT = {"stone": 0.0, "shops": 0.5, "streetTrees": 0.4, "palms": 0.1, "bungalows": 0.3, "openTrees": 1 / 1500}

MATERIALS = {k: {"roughness": 0.9} for k in (
    "facade", "roof", "trim", "asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel",
    "marking", "water", "surf", "prop", "metal", "lamp", "wire")}

ROAD_W = {
    "motorway": 16, "trunk": 14, "primary": 12, "secondary": 10, "tertiary": 8,
    "unclassified": 6.5, "residential": 6.5, "living_street": 5, "service": 4.5, "road": 6,
    "motorway_link": 7, "trunk_link": 7, "primary_link": 7, "secondary_link": 6.5, "tertiary_link": 6,
    "pedestrian": 6, "track": 3.5, "footway": 2.2, "path": 1.8, "cycleway": 2.2, "steps": 2.2,
    "bridleway": 2, "corridor": 0,
}
MAIN = {"motorway", "trunk", "primary", "secondary", "motorway_link", "trunk_link", "primary_link", "secondary_link"}
SIDEWALK = MAIN | {"tertiary", "tertiary_link", "unclassified", "residential"}
FOOT = {"pedestrian", "footway", "path", "cycleway", "steps", "bridleway", "track"}
WATERWAY_W = {"river": 25, "canal": 10, "drain": 4, "ditch": 2.5, "stream": 4}


# ------------------------------------------------------------ OSM parsing
def num(v):
    if v is None:
        return None
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)", str(v).replace(",", "."))
    return float(m.group(1)) if m else None


class Loader:
    def __init__(self, grid):
        self.g = grid

    def coords(self, geom):
        pts = [(p["lon"], p["lat"]) for p in geom if p]
        if len(pts) < 2:
            return None
        lon, lat = np.array(pts).T
        e, n = self.g.en(lon, lat)
        return np.column_stack([e, n])

    def way_line(self, el):
        xy = self.coords(el.get("geometry", []))
        return LineString(xy) if xy is not None else None

    def way_poly(self, el):
        xy = self.coords(el.get("geometry", []))
        if xy is None or len(xy) < 4:
            return None
        nodes = el.get("nodes", [])
        if nodes and nodes[0] != nodes[-1]:
            return None
        p = Polygon(xy)
        if not p.is_valid:
            p = p.buffer(0)
        return p if not p.is_empty and p.area > 0.5 else None

    def rel_poly(self, el):
        outer, inner = [], []
        for m in el.get("members", []):
            if m.get("type") != "way" or "geometry" not in m:
                continue
            xy = self.coords(m["geometry"])
            if xy is None:
                continue
            (inner if m.get("role") == "inner" else outer).append(LineString(xy))
        if not outer:
            return None
        o = unary_union(list(polygonize(unary_union(outer))))
        if inner:
            o = o.difference(unary_union(list(polygonize(unary_union(inner)))))
        o = o.buffer(0)
        return o if not o.is_empty else None


def classify_area(t):
    lu, le, na, ae = t.get("landuse"), t.get("leisure"), t.get("natural"), t.get("aeroway")
    if ae == "apron":
        return "apron"
    if ae == "aerodrome":
        return "airfield"
    if t.get("amenity") == "parking":
        return "parking"
    if t.get("highway") in ("pedestrian", "footway") or t.get("area:highway"):
        return "plaza"
    if le in ("pitch", "stadium", "track"):
        return "pitch"
    if le in ("park", "garden", "golf_course", "playground", "nature_reserve") or lu in ("recreation_ground",):
        return "park"
    if lu in ("grass", "meadow", "village_green", "allotments", "farmland", "orchard", "plant_nursery"):
        return "grass"
    if lu in ("forest",) or na in ("wood",):
        return "park"
    if na in ("wetland",) and t.get("wetland") == "mangrove":
        return "mangrove"
    if na in ("scrub", "heath", "grassland", "wetland"):
        return "scrub"
    if na in ("beach", "sand") or lu == "beach":
        return "sand"
    if lu in ("cemetery",) or t.get("amenity") == "grave_yard":
        return "cemetery"
    return None


def is_water_area(t):
    return (t.get("natural") == "water" or t.get("waterway") in ("riverbank", "dock")
            or t.get("landuse") in ("reservoir", "basin"))


def load_region(path, grid, roads_only):
    """Parse one Overpass dump into feature lists keyed by OSM id."""
    data = json.loads(path.read_text())
    L = Loader(grid)
    f = {"buildings": {}, "areas": {}, "roads": {}, "rails": {}, "runways": {}, "water": {},
         "waterways": {}, "coast": {}, "trees": {}, "elevated": {}}
    for el in data["elements"]:
        t = el.get("tags", {})
        key = f"{el['type'][0]}{el['id']}"
        typ = el["type"]
        if typ == "node":
            if t.get("natural") == "tree":
                e, n = grid.en(el["lon"], el["lat"])
                f["trees"][key] = (e, n, num(t.get("height")))
            continue
        if t.get("natural") == "coastline" and typ == "way":
            ln = L.way_line(el)
            if ln is not None:
                f["coast"][key] = ln
            continue
        if "building" in t and t["building"] != "no" and not roads_only:
            p = L.way_poly(el) if typ == "way" else L.rel_poly(el)
            if p is not None:
                f["buildings"][key] = (p, t)
            continue
        hw = t.get("highway")
        if hw and typ == "way" and t.get("area") != "yes":
            if t.get("tunnel") in ("building_passage", "culvert") or hw not in ROAD_W or ROAD_W[hw] == 0:
                continue
            ln = L.way_line(el)
            if ln is not None:
                w = ROAD_W[hw]
                lanes = num(t.get("lanes"))
                if lanes and hw not in FOOT:
                    w = max(w, min(lanes * 3.3, 24))
                w = num(t.get("width")) or w
                road = (ln, hw, w, t.get("oneway") in ("yes", "1", "true") or t.get("junction") == "roundabout")
                layer = num(t.get("layer")) or 0
                nm = (t.get("name", "") + " " + t.get("name:en", "")).lower()
                # ramps of named flyovers / underpasses are separate, untagged ways: count them in
                if t.get("bridge") in (None, "no") and t.get("tunnel") in (None, "no") and hw not in FOOT:
                    if "underpass" in nm:
                        t = {**t, "tunnel": "yes"}
                    elif "flyover" in nm or "overpass" in nm:
                        t = {**t, "bridge": "yes"}
                if t.get("bridge") not in (None, "no") and not roads_only:
                    f["elevated"][key] = ("bridge", max(1, int(layer)), road)       # flyovers, overpasses
                elif t.get("tunnel") == "yes" and not roads_only:
                    if hw not in FOOT:
                        f["elevated"][key] = ("tunnel", min(-1, int(layer) or -1), road)   # underpasses
                elif t.get("tunnel") != "yes":
                    f["roads"][key] = road
            continue
        if roads_only:
            if is_water_area(t):
                p = L.way_poly(el) if typ == "way" else L.rel_poly(el)
                if p is not None:
                    f["water"][key] = p
            continue
        if t.get("railway") and typ == "way" and t.get("tunnel") != "yes":
            ln = L.way_line(el)
            if ln is not None:
                f["rails"][key] = ln
            continue
        ae = t.get("aeroway")
        if ae in ("runway", "taxiway") and typ == "way":
            ln = L.way_line(el)
            if ln is not None:
                f["runways"][key] = (ln, ae, num(t.get("width")) or (45 if ae == "runway" else 22))
            continue
        if is_water_area(t):
            p = L.way_poly(el) if typ == "way" else L.rel_poly(el)
            if p is not None:
                f["water"][key] = p
            continue
        ww = t.get("waterway")
        if ww in WATERWAY_W and typ == "way" and t.get("tunnel") not in ("yes", "culvert"):
            ln = L.way_line(el)
            if ln is not None:
                f["waterways"][key] = ln.buffer((num(t.get("width")) or WATERWAY_W[ww]) / 2, cap_style="flat")
            continue
        if t.get("natural") == "tree_row" and typ == "way":
            ln = L.way_line(el)
            if ln is not None and ln.length > 0:
                for i, d in enumerate(np.arange(0, ln.length, 9.0)):
                    pt = ln.interpolate(d)
                    f["trees"][f"{key}_{i}"] = (pt.x, pt.y, None)
            continue
        cls = classify_area(t)
        if cls:
            p = L.way_poly(el) if typ == "way" else (L.rel_poly(el) if typ == "relation" else None)
            if p is not None:
                f["areas"][key] = (p, cls)
    return f


# ------------------------------------------------------------- the sea
def sea_polygons(coast_lines, bbox_poly):
    """Water part of bbox_poly from OSM coastline ways (land is on the left of a coastline)."""
    if not coast_lines:
        return None
    clipped = [g for g in (ln.intersection(bbox_poly) for ln in coast_lines) if not g.is_empty]
    if not clipped:
        return None
    segs, dirs = [], []
    for ln in coast_lines:
        c = np.asarray(ln.coords)
        for a, b in zip(c[:-1], c[1:]):
            segs.append(LineString([a, b]))
            dirs.append(b - a)
    tree = STRtree(segs)
    noded = unary_union(clipped + [bbox_poly.boundary])
    water = []
    for face in polygonize(noded):
        face = orient(face, 1.0)  # interior to the left of every ring
        vote = 0.0
        for ring in [face.exterior] + list(face.interiors):
            c = np.asarray(ring.coords)
            for a, b in zip(c[:-1], c[1:]):
                mid = Point((a + b) / 2)
                hit = tree.query(mid.buffer(0.01))
                if len(hit) == 0:
                    continue
                j = min(hit, key=lambda k: segs[k].distance(mid))
                if segs[j].distance(mid) > 0.01:
                    continue
                vote += float(np.dot(b - a, dirs[j]))  # >0: coastline runs with us -> land
        if vote < 0:
            water.append(face)
    return unary_union(water) if water else None


# ---------------------------------------------------------- per-chunk work
G = {}  # worker globals


def _init(state):
    G.update(state)
    G["area_tree"] = STRtree([a[0] for a in state["areas"]]) if state["areas"] else None
    G["road_tree"] = STRtree([r[0] for r in state["roads"]]) if state["roads"] else None
    G["car_roads"] = [r for r in state["roads"] if r[1] not in FOOT]
    G["car_tree"] = STRtree([r[0] for r in G["car_roads"]]) if G["car_roads"] else None
    G["rail_tree"] = STRtree(state["rails"]) if state["rails"] else None
    G["rw_tree"] = STRtree([r[0] for r in state["runways"]]) if state["runways"] else None
    G["bkeys"] = list(state["buildings"])
    G["btree"] = STRtree([state["buildings"][k][0] for k in G["bkeys"]])


def building_height(p, t, rng, lv):
    h = num(t.get("height"))
    if h:
        return max(2.5, min(h, 400))
    levels = num(t.get("building:levels"))
    if levels:
        return max(1, levels + (num(t.get("roof:levels")) or 0)) * FLOOR_H
    b, a = t.get("building", "yes"), p.area
    if b in ("garage", "garages", "shed", "hut", "kiosk", "roof", "carport", "toilets", "service"):
        return FLOOR_H * 1
    if b == "hangar":
        return 16
    if t.get("aeroway") == "terminal" or b == "terminal":
        return 18
    if b in HOUSES:
        return FLOOR_H * rng.choice([2, 2, 3])
    if b in ("mosque", "church", "temple", "religious"):
        return FLOOR_H * 2.5
    if b in ("apartments", "commercial", "office", "hotel", "hospital"):
        return FLOOR_H * rng.randint(max(lv[0], 4), max(lv[1], 8))
    if b in ("industrial", "warehouse", "factory") or a > 3000:
        return FLOOR_H * rng.randint(2, 3)
    if a < 40:
        return FLOOR_H * rng.randint(1, 2)
    return FLOOR_H * rng.randint(lv[0], lv[1])


def road_parts(geoms, clip):
    """Return (asphalt_main, asphalt_minor, foot, sidewalk) polygons clipped to `clip`."""
    main, minor, foot, side = [], [], [], []
    for ln, hw, w, *_ in geoms:
        p = ln.buffer(w / 2, cap_style="round", join_style="round", quad_segs=3)
        if hw in FOOT:
            foot.append(p)
        elif hw in MAIN:
            main.append(p)
        else:
            minor.append(p)
        if hw in SIDEWALK:
            side.append(ln.buffer(w / 2 + 2.5, cap_style="flat", join_style="round", quad_segs=3))
    M = unary_union(main).intersection(clip) if main else None
    m = unary_union(minor).intersection(clip) if minor else None
    if m is not None and M is not None:
        m = m.difference(M)
    car = unary_union([g for g in (M, m) if g is not None]) if (M is not None or m is not None) else None
    F = unary_union(foot).intersection(clip) if foot else None
    if F is not None and car is not None:
        F = F.difference(car)
    S = unary_union(side).intersection(clip) if side else None
    if S is not None and car is not None:
        S = S.difference(car)
    return M, m, F, S


def _sample(ln, step, phase, area):
    """Distances along `ln` every `step` m whose points fall inside `area` (with margin)."""
    if ln.length < step:
        return np.array([])
    ds = np.arange(phase, ln.length, step)
    pts = shapely.line_interpolate_point(ln, ds)
    keep = shapely.intersects(area, pts)
    return ds[keep]


def _frame(ln, d):
    """Point and unit tangent (east, north) at distance d along ln."""
    a = ln.interpolate(max(0.0, d - 0.5))
    b = ln.interpolate(min(ln.length, d + 0.5))
    p = ln.interpolate(d)
    t = np.array([b.x - a.x, b.y - a.y])
    n = np.linalg.norm(t)
    return np.array([p.x, p.y]), (t / n if n > 1e-6 else np.array([1.0, 0.0]))


def markings(roads, cbox, car):
    """Road paint: tools/map/markings.py (centre and edge lines that stop before junctions, no lines between the
    halves of a dual carriageway). The old rule below is kept for reference only."""
    import markings as MK
    return MK.paint(roads, cbox, car, None, MAIN, FOOT)


def markings_old(roads, cbox, car):
    """Dashed centre lines on two-way roads, solid edge lines on main roads."""
    parts = []
    near = cbox.buffer(8)
    for ln, hw, w, oneway in roads:
        if hw in FOOT or hw == "service" or w < 6.4:
            continue
        if not oneway:
            for d in _sample(ln, 10.0, 0.0, near):
                seg = shapely.ops.substring(ln, d, min(d + 3.5, ln.length))
                if seg.length > 0.5:
                    parts.append(seg.buffer(0.08, cap_style="flat"))
        if hw in MAIN and w >= 10:
            lc = ln.intersection(near)
            for side in (1, -1):
                try:
                    off = ln.offset_curve(side * (w / 2 - 0.7), join_style="mitre").intersection(near)
                except Exception:
                    continue
                if not off.is_empty and lc.length > 0:
                    parts.append(off.buffer(0.08, cap_style="flat"))
    if not parts:
        return None
    return unary_union(parts).intersection(car)


def streetlights(roads, clip, lights):
    """Pole positions (drawn instanced by the viewer): (east, north, yaw towards the road)."""
    for ln, hw, w, _ in roads:
        if hw not in MAIN:
            continue
        sides = (1, -1) if w >= 10 else (1,)
        for d in _sample(ln, 32.0, 6.0, clip.buffer(w)):
            p, t = _frame(ln, d)
            left = np.array([-t[1], t[0]])
            for s in sides:
                q = p + left * s * (w / 2 + 1.0)
                if clip.contains(Point(q)):
                    inward = -left * s
                    lights.append((q[0], q[1], math.atan2(inward[1], inward[0])))


# ---- flyovers, overpasses and underpasses ---------------------------------------------------------
DECK_H = 6.2          # deck height per OSM layer (m)
RAMP = 0.065          # road ramp slope (6.5 %)
STAIR = 0.45          # footbridge stairs
TRENCH_D = 6.0        # underpass depth


def road_structures(elevated, cover):
    """Join connected bridge (or tunnel) ways of the same level into chains and give each a height profile:
    ramps from street level at the chain ends up (or down) to the full level in the middle."""
    groups = defaultdict(list)
    for kind, layer, (ln, hw, w, oneway) in elevated.values():
        if not ln.intersects(cover.buffer(60)):
            continue
        groups[(kind, layer, hw in FOOT)].append((ln, hw, w))
    out = []
    for (kind, layer, foot), items in groups.items():
        merged = linemerge([ln for ln, _, _ in items])
        lines = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
        for ln in lines:
            if ln.length < 8:
                continue
            near = [it for it in items if it[0].distance(ln) < 0.5]
            w = max((it[2] for it in near), default=7.0)
            hw = max(near, key=lambda it: it[2])[1] if near else "residential"
            level = (DECK_H * layer + (0.0 if layer == 1 else 0)) if kind == "bridge" else -TRENCH_D
            if foot and kind == "bridge":
                level = 5.6
            slope = STAIR if foot else RAMP
            out.append({"kind": kind, "line": ln, "w": w, "hw": hw, "level": level, "slope": slope, "foot": foot,
                        "foot_poly": None,
                        "foot": ln.buffer(w / 2 + (0.8 if kind == "bridge" else 1.2), cap_style="flat")})
    return out


def under_slab(mb, geom, y_top, depth, color):
    """Concrete slab under a road that crosses over an underpass: downward-facing underside + edge walls."""
    from meshkit import triangulate
    for poly in polygons(geom):
        if poly.area < 2:
            continue
        verts, tris = triangulate(poly)
        if len(tris) == 0:
            continue
        x, z = mb._xz(verts)
        pos = np.stack([x, np.full(len(x), y_top - depth), z], 1)
        tris = np.asarray(tris).reshape(-1, 3)
        fn = np.cross(pos[tris[:, 1]] - pos[tris[:, 0]], pos[tris[:, 2]] - pos[tris[:, 0]])
        tris[fn[:, 1] > 0] = tris[fn[:, 1] > 0][:, [0, 2, 1]]
        nrm = np.tile([0.0, -1.0, 0.0], (len(pos), 1))
        mb.prim("concrete").add(pos, nrm, np.stack([x, z], 1) * 0.25, mb._rgba(color, len(pos)), tris)
        mb.walls(poly, y_top - depth, y_top, color, "concrete", facade_uv=False)


def _profile(L, s, level, slope):
    """Height at distance s along a chain of length L."""
    return float(np.sign(level) * min(abs(level), slope * s, slope * (L - s)))


def _strip(mb, mat, left, right, color, uv_scale=1 / 6, up=True):
    """Quad strip between two polylines (n x 3 game coords: x, y, z) with smooth up/down normals."""
    n = len(left)
    pos = np.concatenate([left, right])
    nrm = np.zeros_like(pos)
    nrm[:, 1] = 1.0 if up else -1.0
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(left[:, [0, 2]], axis=0), axis=1))])
    width = np.linalg.norm(right[0, [0, 2]] - left[0, [0, 2]])
    uv = np.concatenate([np.stack([np.zeros(n), along], 1), np.stack([np.full(n, width), along], 1)]) * uv_scale
    k = np.arange(n - 1)
    tri = np.concatenate([np.stack([k, k + 1, k + n + 1], 1), np.stack([k, k + n + 1, k + n], 1)])
    p = pos
    fn = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]])
    flip = (fn[:, 1] < 0) if up else (fn[:, 1] > 0)
    tri[flip] = tri[flip][:, [0, 2, 1]]
    mb.prim(mat).add(pos, nrm, uv, mb._rgba(color, 2 * n), tri)


def _wall(mb, mat, bottom, top, color, outward, uv_scale=0.5):
    """Vertical-ish strip from a bottom to a top polyline, normals along `outward` (n x 3)."""
    n = len(bottom)
    pos = np.concatenate([bottom, top])
    nrm = np.concatenate([outward, outward])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bottom[:, [0, 2]], axis=0), axis=1))])
    uv = np.concatenate([np.stack([along, bottom[:, 1]], 1), np.stack([along, top[:, 1]], 1)]) * uv_scale
    k = np.arange(n - 1)
    tri = np.concatenate([np.stack([k, k + 1, k + n + 1], 1), np.stack([k, k + n + 1, k + n], 1)])
    fn = np.cross(pos[tri[:, 1]] - pos[tri[:, 0]], pos[tri[:, 2]] - pos[tri[:, 0]])
    flip = (fn * nrm[tri[:, 0]]).sum(1) < 0
    tri[flip] = tri[flip][:, [0, 2, 1]]
    mb.prim(mat).add(pos, nrm, uv, mb._rgba(color, 2 * n), tri)


def structure_geometry(mb, st, cbox):
    """Deck / trench pieces of one structure that fall in this chunk (sampled every ~3 m)."""
    ln, L = st["line"], st["line"].length
    n = max(2, int(L / 3.0) + 1)
    d = np.linspace(0, L, n)
    pts = np.array([[ln.interpolate(x).x, ln.interpolate(x).y] for x in d])
    h = np.array([_profile(L, x, st["level"], st["slope"]) for x in d])
    tan = np.gradient(pts, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True) + 1e-9
    left = np.stack([-tan[:, 1], tan[:, 0]], 1)
    # keep only samples whose segment touches this chunk (with a sample of overlap at the borders)
    inside = np.array([cbox.buffer(4).contains(Point(p)) for p in pts])
    if not inside.any():
        return
    keep = inside.copy()
    keep[1:] |= inside[:-1]
    keep[:-1] |= inside[1:]
    idx = np.flatnonzero(keep)
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
    hw2 = st["w"] / 2 + (0.5 if not st["foot"] else 0.2)
    concrete = srgb((188, 184, 176))

    def G(en, y):              # east/north + height -> game coords
        x, z = mb._xz(en)
        return np.stack([x, y, z], 1)
    for r in runs:
        if len(r) < 2:
            continue
        P, H, Lf = pts[r], h[r], left[r]
        nl_x, nl_z = mb._xz(P + Lf) [0] - mb._xz(P)[0], mb._xz(P + Lf)[1] - mb._xz(P)[1]
        nL = np.stack([nl_x, np.zeros(len(r)), nl_z], 1)
        if st["kind"] == "bridge":
            surf = H + 0.12
            l_edge, r_edge = P + Lf * hw2, P - Lf * hw2
            _strip(mb, "asphalt", G(l_edge, surf), G(r_edge, surf), T["asphalt_main"] if not st["foot"] else T["footway"],
                   uv_scale=1 / 6)
            if not st["foot"] and len(r) > 2:          # dashed centre line
                for a in range(0, len(r) - 1, 2):
                    seg = P[a:a + 2]
                    if len(seg) < 2:
                        continue
                    l2, r2 = seg + Lf[a:a + 2] * 0.07, seg - Lf[a:a + 2] * 0.07
                    _strip(mb, "marking", G(l2, surf[a:a + 2] + 0.02), G(r2, surf[a:a + 2] + 0.02), T["marking"], uv_scale=0.5)
            under = np.maximum(H - 0.9, 0.0)
            _strip(mb, "concrete", G(l_edge, under), G(r_edge, under), concrete, uv_scale=0.25, up=False)
            for sgn, edge in ((1, l_edge), (-1, r_edge)):
                _wall(mb, "concrete", G(edge, under), G(edge, surf + (0.95 if not st["foot"] else 1.1)), concrete, nL * sgn)
                inner = edge - Lf * sgn * 0.25
                _wall(mb, "concrete", G(inner, surf), G(inner, surf + (0.95 if not st["foot"] else 1.1)), concrete, -nL * sgn)
                _strip(mb, "concrete", G(edge, surf + (0.95 if not st["foot"] else 1.1)),
                       G(inner, surf + (0.95 if not st["foot"] else 1.1)), concrete, uv_scale=0.5)
            # pillars every ~24 m under the raised part
            dd = d[r]
            for k in range(len(r)):
                if under[k] > 2.5 and (int(dd[k] // 24) != int((dd[k] - 3.01) // 24)):
                    c = P[k]
                    if cbox.contains(Point(c)):
                        ang = math.atan2(tan[r][k][1], tan[r][k][0])
                        mb.box(c[0], c[1], 0.0, 1.3, min(st["w"] * 0.55, 9.0), under[k], concrete, "concrete", ang)
        else:   # underpass: sunken road between retaining walls
            surf = H + 0.1
            l_edge, r_edge = P + Lf * hw2, P - Lf * hw2
            _strip(mb, "asphalt", G(l_edge, surf), G(r_edge, surf), T["asphalt_main"], uv_scale=1 / 6)
            for sgn, edge in ((1, l_edge), (-1, r_edge)):
                wall_top = np.full(len(r), 1.0)
                _wall(mb, "concrete", G(edge, surf), G(edge, wall_top), concrete, -nL * sgn)
                outer = edge + Lf * sgn * 0.3
                _strip(mb, "concrete", G(edge, wall_top), G(outer, wall_top), concrete, uv_scale=0.5)
                _wall(mb, "concrete", G(outer, np.zeros(len(r))), G(outer, wall_top), concrete, nL * sgn)


# ---- keep street furniture off the carriageway (every chunk checks against the real asphalt nearby)
PROP_R = {"chai-stall": 0.9, "food-cart": 1.0, "charpai": 1.0, "plastic-chair": 0.35, "plastic-table": 0.5,
          "pmt-transformer": 0.35}
KERB = 0.35   # extra clearance from the asphalt edge


def car_context(cbox):
    """Asphalt of every car road near this chunk (not clipped, so poles at chunk edges see the far lane)."""
    if G["road_tree"] is None:
        return None
    ps = [ln.buffer(w / 2, cap_style="round", join_style="round", quad_segs=3)
          for ln, hw, w, *_ in (G["roads"][i] for i in G["road_tree"].query(cbox.buffer(45))) if hw not in FOOT]
    ps += [st["foot"] for st in G.get("structures", []) if st["kind"] == "tunnel" and st["foot"].intersects(cbox.buffer(45))]
    if not ps:
        return None
    car = unary_union(ps)
    shapely.prepare(car)
    return car


def off_road(car, q, r, max_move):
    """Return a spot near q whose r-disc is clear of the asphalt and of buildings, or None to drop it.
    A spot on the road moves the short way out to the pavement; too far (e.g. the other carriageway) = drop."""
    pt = Point(q)
    if car is None or (not car.intersects(pt.buffer(r + KERB, quad_segs=2))):
        return np.asarray(q, float)
    edge = shapely.ops.nearest_points(car.boundary, pt)[0]
    v = np.array([edge.x - pt.x, edge.y - pt.y])
    L = float(np.hypot(*v))
    if L < 1e-6:
        return None
    v /= L
    if not car.contains(pt):
        v = -v                       # outside but too close: step away from the edge
    cand = np.array([edge.x, edge.y]) + v * (r + KERB + 0.05)
    if np.hypot(*(cand - q)) > max_move:
        return None
    if car.intersects(Point(cand).buffer(r + KERB * 0.8, quad_segs=2)) or not free_spot(cand, r):
        return None
    return cand


def fix_lights(car, lights, clip):
    """Lights only on the pavement or a real median, never on the carriageway, at least 9 m apart."""
    out = []
    for e, n, yaw in lights:
        q = off_road(car, (e, n), 0.3, 4.0)
        if q is None or not clip.contains(Point(q)):
            continue
        if any((q[0] - a) ** 2 + (q[1] - b) ** 2 < 81 for a, b, _ in out):
            continue
        if car is not None:          # head towards the nearest asphalt
            edge = shapely.ops.nearest_points(car.boundary, Point(q))[0]
            yaw = math.atan2(edge.y - q[1], edge.x - q[0])
        out.append((float(q[0]), float(q[1]), yaw))
    return out


def fix_props(car, props):
    """Ground-level street props: move off the road or drop. Roof props (y > 1) are left alone."""
    out = []
    for e, n, y, yaw, k in props:
        name = PROP_KINDS[k]
        if y > 1 or name not in PROP_R:
            out.append((e, n, y, yaw, k))
            continue
        q = off_road(car, (e, n), PROP_R[name], 2.5)
        if q is not None:
            out.append((float(q[0]), float(q[1]), y, yaw, k))
    return out


def _interior_point(p, rng, margin=1.5, tries=12):
    inner = p.buffer(-margin)
    if inner.is_empty:
        return None
    e0, n0, e1, n1 = inner.bounds
    for _ in range(tries):
        q = Point(rng.uniform(e0, e1), rng.uniform(n0, n1))
        if inner.contains(q):
            return q
    return None


def style_building(k, p, t, h, look, road_dist, rng):
    """Choose facade family (+ shopfront ground floor) the way Karachi streets mix them."""
    b, a = t.get("building", "yes"), p.area
    if h >= 40:
        fam = "tower" if rng.random() < 0.7 else "block"
    elif b in HOUSES or (h <= 10 and a < 450 and rng.random() < look["bungalows"]):
        fam = "bungalow"
    elif t.get("historic") or t.get("heritage") or (h <= 16 and rng.random() < look["stone"]):
        fam = "stone"
    else:
        fam = "apartment" if rng.random() < 0.65 else "block"
    shop = (fam in ("apartment", "block", "stone") and h >= 6 and a < 6000 and road_dist < 7
            and rng.random() < look["shops"])
    return fam, shop


DET_BALCONY, DET_AC, DET_DOOR, DET_GATE, DET_SIGN = 0, 1, 2, 3, 4
N_SIGNS = 48  # signboards in assets/game/textures/signs.jpg (tools/props/signs.json)

# TRELLIS props (assets/game/props/<name>.glb), index = kind in the chunk sidecar "props"
PROP_KINDS = ["chai-stall", "charpai", "dish-antenna", "food-cart", "pmt-transformer", "plastic-chair", "tomb-panel",
              "plastic-table"]
PROP = {n: i for i, n in enumerate(PROP_KINDS)}


def add_prop(e, n, y, yaw, name):
    G["_props"].append((e, n, y, yaw, PROP[name]))


def look_at(pt):
    for rid, bb in G["look_boxes"]:
        if bb.contains(pt):
            return G["looks"][rid]
    return LOOK_DEFAULT


def free_spot(q, r=0.8):
    """True if a circle of radius r at q touches no building."""
    c = Point(q).buffer(r, quad_segs=2)
    return not any(G["buildings"][G["bkeys"][j]][0].intersects(c) for j in G["btree"].query(c))


def street_props(roads, clip):
    """Chai stalls with plastic chairs, bun kebab carts and pole transformers along pavements."""
    for ln, hw, w, oneway in roads:
        if hw not in SIDEWALK or ln.length < 40:
            continue
        c0 = ln.coords[0]
        rng = random.Random(int(c0[0] * 31 + c0[1] * 17))
        look = look_at(ln.interpolate(0.5, normalized=True))
        for d in _sample(ln, 40.0, rng.uniform(0, 40), clip.buffer(w)):
            p, t = _frame(ln, d)
            left = np.array([-t[1], t[0]])
            along = math.atan2(t[1], t[0])
            for s in (1, -1):
                out = left * s                      # from the road towards the buildings
                to_road = math.atan2(-out[1], -out[0])
                r = rng.random()
                if hw in ("residential", "tertiary", "tertiary_link", "unclassified") and r < 0.16:
                    q = p + out * (w / 2 + 0.45)    # at the kerb
                    if clip.contains(Point(q)) and free_spot(q, 0.4):
                        add_prop(q[0], q[1], 0.18, along, "pmt-transformer")
                elif r < 0.16 + 0.12 * look["shops"]:
                    q = p + out * (w / 2 + 1.5)     # middle of the pavement
                    if clip.contains(Point(q)) and free_spot(q, 1.0):
                        add_prop(q[0], q[1], 0.18, to_road, "chai-stall")
                        tb = q + t * rng.choice((-1, 1)) * 2.3 + out * 0.1
                        if rng.random() < 0.6 and free_spot(tb, 0.5):
                            # a green table with 2-3 chairs pulled up to it, facing the table
                            add_prop(tb[0], tb[1], 0.18, along + rng.uniform(-0.2, 0.2), "plastic-table")
                            for a in rng.sample(range(4), rng.randint(2, 3)):
                                ang = along + a * math.pi / 2 + rng.uniform(-0.25, 0.25)
                                c = tb + 0.75 * np.array([math.cos(ang), math.sin(ang)])
                                if free_spot(c, 0.3):
                                    add_prop(c[0], c[1], 0.18, ang + math.pi, "plastic-chair")
                        for k in range(rng.randint(1, 2)):
                            side = rng.choice((-1, 1)) * rng.uniform(1.4, 2.6)
                            c = q + t * side + out * rng.uniform(-0.5, 0.4)
                            if free_spot(c, 0.35):
                                add_prop(c[0], c[1], 0.18, rng.uniform(0, 2 * math.pi), "plastic-chair")
                        if rng.random() < 0.35:
                            c = q + t * rng.choice((-1, 1)) * 3.4 + out * 0.4
                            if free_spot(c, 0.9):
                                add_prop(c[0], c[1], 0.18, along, "charpai")
                elif hw in MAIN and r < 0.16 + 0.12 * look["shops"] + 0.05 * look["shops"]:
                    q = p + out * (w / 2 + 1.3)
                    if clip.contains(Point(q)) and free_spot(q, 1.0):
                        add_prop(q[0], q[1], 0.18, along, "food-cart")


WIRED = {"primary", "secondary", "tertiary", "unclassified", "residential", "secondary_link", "tertiary_link"}


def _catenary(a, b, ha, hb, sag, n=10):
    t = np.linspace(0, 1, n)
    e = a[0] + (b[0] - a[0]) * t
    nn = a[1] + (b[1] - a[1]) * t
    y = ha + (hb - ha) * t - sag * 4 * t * (1 - t)
    return np.stack([e, nn, y], 1)


def overhead_wires(mb, roads, clip, lights, props, seed):
    """Karachi's tangle of cables on busy shop streets only: along the road between poles (street lights,
    transformer poles), some spans across the street, and service drops from poles to the facades."""
    anchors = [(e, n) for e, n, _ in lights] + [(q[0], q[1]) for q in props if q[4] == PROP["pmt-transformer"]]
    if not anchors:
        return 0
    A = [Point(a) for a in anchors]
    col = (28, 28, 30)
    count = 0
    for ln, hw, w, _ in roads:
        if hw not in WIRED or ln.length < 30:
            continue
        mid = ln.interpolate(0.5, normalized=True)
        rng = random.Random(seed ^ int(mid.x * 13 + mid.y * 7))
        if look_at(mid)["shops"] < 0.6 or rng.random() > 0.75:   # some streets only
            continue
        near = [(ln.project(p), p) for p in A if ln.distance(p) < w / 2 + 4]
        if len(near) < 2:
            continue
        sides = {1: [], -1: []}
        for s_, p in near:
            q = ln.interpolate(s_)
            q2 = ln.interpolate(min(ln.length, s_ + 1))
            cr = (q2.x - q.x) * (p.y - q.y) - (q2.y - q.y) * (p.x - q.x)
            sides[1 if cr > 0 else -1].append((s_, p))
        for sd, lst in sides.items():
            lst.sort(key=lambda x: x[0])
            for (s0, p0), (s1, p1) in zip(lst, lst[1:]):
                gap = s1 - s0
                if not 12 < gap < 60:
                    continue
                for k in range(rng.randint(2, 4)):            # a bundle along the road
                    h = 7.4 + 0.3 * k + rng.uniform(-0.1, 0.1)
                    off = np.array([0.0, 0.0]) if k == 0 else np.array([rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)])
                    pts = _catenary(np.array([p0.x, p0.y]) + off, np.array([p1.x, p1.y]) + off, h, h + rng.uniform(-0.2, 0.2),
                                    gap * rng.uniform(0.025, 0.05))
                    mb.wire(pts, 0.024, col)
                    count += 1
            for s0, p0 in lst:
                if sd == 1 and rng.random() < 0.5:             # across the street
                    other = [x for x in sides[-1] if abs(x[0] - s0) < 14]
                    if other:
                        s1, p1 = min(other, key=lambda x: abs(x[0] - s0))
                        span = p0.distance(p1)
                        for k in range(rng.randint(1, 3)):
                            h = 7.0 + 0.35 * k
                            mb.wire(_catenary(np.array([p0.x, p0.y]), np.array([p1.x, p1.y]), h, h, span * rng.uniform(0.03, 0.06)), 0.024, col)
                            count += 1
                if rng.random() < 0.6:                          # service drops to the buildings
                    probe = p0.buffer(18)
                    best = None
                    for j in G["btree"].query(probe):
                        poly = G["buildings"][G["bkeys"][j]][0]
                        poly = max(polygons(poly), key=lambda q: q.area)
                        q = shapely.ops.nearest_points(poly.exterior, p0)[0]
                        d_ = q.distance(p0)
                        if 3 < d_ < 18 and (best is None or d_ < best[0]):
                            best = (d_, q)
                    if best:
                        d_, q = best
                        for k in range(rng.randint(1, 2)):
                            tgt = np.array([q.x, q.y]) + rng.uniform(-1.5, 1.5) * np.array([1.0, 0.0])
                            mb.wire(_catenary(np.array([p0.x, p0.y]), tgt, 7.2 - 0.3 * k, rng.uniform(4.2, 6.5), d_ * 0.04), 0.018, col)
                            count += 1
    return count


def graveyard(poly, rng):
    """Rows of tombs (north-south, as in Karachi graveyards) inside a cemetery polygon."""
    e0, n0, e1, n1 = poly.bounds
    n = 0
    for x in np.arange(e0 + 1.5, e1, 3.0):
        for y in np.arange(n0 + 1.5, n1, 3.6):
            if rng.random() > 0.7:
                continue
            q = (x + rng.uniform(-0.4, 0.4), y + rng.uniform(-0.4, 0.4))
            if poly.contains(Point(q)):
                add_prop(q[0], q[1], 0.03, math.pi / 2 + rng.uniform(-0.08, 0.08), "tomb-panel")
                n += 1
                if n >= 600:
                    return


def facade_details(k, p, h, fam, shop, road_lines, rng, details):
    """Balconies, split AC units and doors as instances on street-facing, free-standing walls.

    Each detail: (east, north, y, yaw, kind). yaw turns the model's +x (pointing out of the wall)."""
    if fam == "tower" or h < 3:
        return
    floors = int(h // FLOOR_H)
    p = max(polygons(p), key=lambda q: q.area)  # multipolygon buildings: dress the main part
    ext = np.asarray(orient(p, 1.0).exterior.coords)
    # window bays are numbered continuously around the ring exactly like MeshBuilder.walls()
    seg_len = [float(np.hypot(*(b_ - a_))) for a_, b_ in zip(ext[:-1], ext[1:])]
    bay_count = [max(1, int(round(L / BAY_W))) if L > 1e-3 else 0 for L in seg_len]
    bay_start = np.concatenate([[0], np.cumsum(bay_count)[:-1]]).astype(int)
    edges = []
    for si, (a_, b_) in enumerate(zip(ext[:-1], ext[1:])):
        d = b_ - a_
        L = float(np.hypot(*d))
        if L < 3.0:
            continue
        nrm = np.array([d[1], -d[0]]) / L
        mid = (a_ + b_) / 2
        probe = Point(mid + nrm * 1.6)
        # party wall: another building right outside this wall -> no details here
        if any(G["bkeys"][j] != k and G["buildings"][G["bkeys"][j]][0].intersects(probe) for j in G["btree"].query(probe)):
            continue
        road = min((Point(mid).distance(ln) - w / 2 for ln, w in road_lines), default=99.0)
        edges.append((road, -L, a_, d / L, L, nrm, si))
    if not edges:
        return None
    edges.sort(key=lambda e: (e[0], e[1]))
    front = edges[0]
    yaw_of = lambda nrm: math.atan2(nrm[1], nrm[0])
    # front door (shops have shutters instead): centred in one window bay, whose ground-floor window the
    # facade shader then leaves out (door bay travels in the 4th facade byte)
    door_bay = None
    if not shop:
        road, _, a_, u, L, nrm, si = front
        nb = bay_count[si]
        j = nb // 2 if nb < 3 else rng.randint(1, nb - 2)
        pos = a_ + u * (L * (j + 0.5) / nb)
        door_bay = int(bay_start[si] + j)
        details.append((pos[0], pos[1], 0.0, yaw_of(nrm), DET_GATE if fam == "bungalow" else DET_DOOR, FAMILY[fam]))  # family picks the door style
        if fam != "bungalow" and rng.random() < 0.14:
            c = pos + u * rng.choice((-1, 1)) * 2.1 + nrm * 0.95
            if free_spot(c, 0.8):
                add_prop(c[0], c[1], 0.18, yaw_of(u), "charpai")
    if floors < 2:
        return door_bay
    budget_bal, budget_ac = 48, 24
    use = edges[:2] if fam in ("apartment", "stone", "block") else edges[:1]
    for road, _, a_, u, L, nrm, _si in use:
        bays = max(1, int(round(L / 3.0)))
        yaw = yaw_of(nrm)
        bal_cols = set()
        if fam in ("apartment", "stone") and road < 25:
            start = rng.randint(0, 1)
            bal_cols = {c for c in range(start, bays, 2) if rng.random() < 0.8}
        for c in range(bays):
            pos = a_ + u * (L * (c + 0.5) / bays)
            for f in range(1, floors):
                if shop and road < 7 and f == 1:
                    continue                  # first floor above a shopfront carries the signboards
                if c in bal_cols and budget_bal > 0:
                    details.append((pos[0], pos[1], f * FLOOR_H, yaw, DET_BALCONY))
                    budget_bal -= 1
                elif fam in ("apartment", "block", "stone") and budget_ac > 0 and rng.random() < 0.14:
                    side = rng.choice((-0.9, 0.9))
                    q = pos + u * side
                    details.append((q[0], q[1], f * FLOOR_H + 0.35, yaw, DET_AC))
                    budget_ac -= 1
    return door_bay


def building(mb, k, p, t, look, tanks, details):
    rng = random.Random(k)
    h = building_height(p, t, rng, G["levels"][k])
    road_dist, road_lines = 99.0, []
    if G["car_tree"] is not None:
        for i in G["car_tree"].query(p.buffer(15)):
            ln, hw, w, _ = G["car_roads"][i]
            dd = p.distance(ln) - w / 2
            if dd < 8:
                road_lines.append((ln, w))
            road_dist = min(road_dist, dd)
    fam, shop = style_building(k, p, t, h, look, road_dist, rng)
    if fam == "stone":
        wall = T["white"]
    elif fam == "tower":
        wall = tint((236, 240, 244))
    elif fam == "bungalow":
        wall = rng.choice(HOUSE_WALLS)
    else:
        wall = rng.choice(WALLS)
    seed = rng.random()
    door_bay = facade_details(k, p, h, fam, shop, road_lines, rng, details)
    roofc = rng.choice(ROOFS)
    parts = polygons(p)
    main = max(parts, key=lambda q: q.area)
    for part in parts:              # the door bay belongs to the main part's walls only
        mb.extrude(part, 0.0, h, wall, roofc, "facade", "roof",
                   facade=(FAMILY[fam], FAMILY["shop"] if shop else -1, seed, door_bay if part is main else None))
    G["_lodinfo"] = (h, wall, roofc, fam)
    trim = tuple(int(v * 0.93) for v in wall)
    # parapet around flat roofs
    if fam != "tower" and h >= 5 and p.area > 25:
        ring = p.difference(p.buffer(-0.25, join_style="mitre"))
        if not ring.is_empty:
            mb.extrude(ring, h, h + 1.0, trim, trim, "roof", "roof", facade_uv=False)
    # roof clutter: black Dura water tanks, stair rooms ("mumty"), plant boxes on towers
    if fam == "tower":
        q = _interior_point(p, rng, 4)
        if q is not None:
            mb.box(q.x, q.y, h, rng.uniform(6, 12), rng.uniform(5, 9), 4.0, tint((200, 200, 200)), "roof", rng.uniform(0, math.pi))
    elif p.area > 30 and rng.random() < 0.85:
        for _ in range(min(4, 1 + int(p.area // 260))):
            q = _interior_point(p, rng, 1.4)
            if q is not None:
                tanks.append((q.x, q.y, h, rng.uniform(0.55, 0.8), rng.uniform(1.1, 1.5), rng.choice(TANKS)))
        if p.area > 40 and rng.random() < 0.35:
            q = _interior_point(p, rng, 1.6)
            if q is not None:
                add_prop(q.x, q.y, h, rng.uniform(0, 2 * math.pi), "dish-antenna")
        if fam in ("apartment", "block", "stone") and p.area > 150 and h >= 9:
            q = _interior_point(p, rng, 3)
            if q is not None:
                mb.box(q.x, q.y, h, 3.2, 3.6, 2.8, trim, "roof", rng.uniform(0, math.pi))
    # awnings over shopfronts that face the street
    if shop and road_lines:
        col = rng.choice(AWNINGS)
        ext = np.asarray(orient(max(polygons(p), key=lambda q: q.area), 1.0).exterior.coords)
        for a_, b_ in zip(ext[:-1], ext[1:]):
            d = b_ - a_
            L = float(np.hypot(*d))
            if L < 2.5:
                continue
            mid = Point((a_ + b_) / 2)
            if min(mid.distance(ln) - w / 2 for ln, w in road_lines) > 7:
                continue
            nrm = np.array([d[1], -d[0]]) / L  # outward for a CCW exterior
            strip = Polygon([a_, b_, b_ + nrm * 1.1, a_ + nrm * 1.1])
            # (no 3D awning strip: the photo shopfronts already show their fabric awnings, and a slab here
            #  cut across the signboards)
            # signboards above the awning, one per shop width (about every 5.5 m), each its own shop
            n_sh = max(1, int(L // 5.5))
            seg = L / n_sh
            for j in range(n_sh):
                if rng.random() < 0.12:                  # an unsigned shop now and then
                    continue
                # boards fit the clear wall between the top of the shop (3.2 m) and the first-floor windows
                # (~4.1 m): at most 0.85 m tall, 4:1 like the artwork, never wider than the shop
                hgt = min(0.85, seg * rng.uniform(0.72, 0.9) / 4)
                if hgt < 0.45:
                    continue
                w = hgt * 4
                q = a_ + d / L * (seg * (j + 0.5)) + nrm * 0.08
                details.append((q[0], q[1], 3.27 + hgt / 2, math.atan2(nrm[1], nrm[0]), DET_SIGN, rng.randrange(N_SIGNS), round(w, 2)))


def build_chunk(job):
    cx, cz, bkeys = job
    g, cover = G["grid"], G["cover"]
    e0, n0, e1, n1 = g.chunk_box_en(cx, cz)
    cbox = box(e0, n0, e1, n1)
    clip = cbox.intersection(cover)
    mb = MeshBuilder((e0, n1))  # chunk origin = NW corner -> local x in [0,200], z in [0,200]
    lod = LodBuilder((e0, n1))     # far, low-detail copy of this chunk (see lod.py)
    lights, tanks, details = [], [], []
    G["_props"] = []
    G["_car"] = None
    if not clip.is_empty:
        # ground areas, one union per class so equal layers never z-fight
        if G["area_tree"] is not None:
            per = defaultdict(list)
            for i in G["area_tree"].query(cbox):
                p, cls = G["areas"][i]
                per[cls].append(p)
            for cls, ps in per.items():
                y, col, mat, rep = AREAS[cls]
                u = unary_union(ps).intersection(clip)
                mb.flat(u, y, tint(col), mat, uv_scale=1 / rep)
                lod.flat(u, y, lod_col(mat, tint(col)))
                if cls == "cemetery" and not u.is_empty:
                    graveyard(u, random.Random(cx * 7919 + cz))
        car_ctx = car_context(cbox)
        G["_car"] = car_ctx
        if G["road_tree"] is not None:
            near = [G["roads"][i] for i in G["road_tree"].query(cbox.buffer(15))]
            if near:
                M, m, F, S = road_parts(near, clip)
                if M is not None:
                    mb.flat(M, 0.09, T["asphalt_main"], "asphalt", uv_scale=1 / 6)
                if m is not None:
                    mb.flat(m, 0.085, T["asphalt"], "asphalt", uv_scale=1 / 6)
                car_lod = unary_union([x for x in (M, m) if x is not None])
                if not car_lod.is_empty:
                    lod.flat(car_lod, 0.09, lod_col("asphalt", T["asphalt"]), tol=1.5, min_area=10)
                if F is not None:
                    mb.flat(F, 0.14, T["footway"], "paving", uv_scale=1 / 3.9)
                if S is not None:
                    for poly in polygons(S):
                        if poly.area > 1:
                            mb.extrude(poly, 0.0, 0.26, T["curb"], T["sidewalk"], "concrete", "paving",
                                       facade_uv=False, top_uv=1 / 3.9)
                car = unary_union([x for x in (M, m) if x is not None])
                for i in G.get("st_by_chunk", {}).get((cx, cz), []):      # roads over an underpass
                    st = G["structures"][i]
                    if st["kind"] == "tunnel" and not car.is_empty:
                        over = car.intersection(st["foot"])
                        if not over.is_empty:
                            under_slab(mb, over, 0.09, 0.8, srgb((188, 184, 176)))
                if not car.is_empty:
                    mk = markings(near, cbox, car)
                    if mk is not None and not mk.is_empty:
                        mb.flat(mk, 0.095, T["marking"], "marking", uv_scale=0.5)
                streetlights(near, clip, lights)
                lights[:] = fix_lights(car_ctx, lights, clip)
                street_props(near, clip)
                G["_props"] = fix_props(car_ctx, G["_props"])
                overhead_wires(mb, near, clip, lights, G["_props"], cx * 7919 + cz * 104729)
        if G["rail_tree"] is not None:
            rails = [G["rails"][i] for i in G["rail_tree"].query(cbox.buffer(5))]
            if rails:
                mb.flat(unary_union([r.buffer(2.2, cap_style="flat") for r in rails]).intersection(clip), 0.11,
                        T["rail"], "gravel", uv_scale=1 / 3)
                steel = unary_union([r.offset_curve(s * 0.72).buffer(0.05, cap_style="flat") for r in rails for s in (1, -1)])
                mb.extrude(steel.intersection(clip), 0.11, 0.26, tint((120, 112, 104)), tint((150, 150, 150)), "prop", "prop", facade_uv=False)
        if G["rw_tree"] is not None:
            rws = [G["runways"][i] for i in G["rw_tree"].query(cbox.buffer(40))]
            if rws:
                tw = [ln.buffer(w / 2, cap_style="flat") for ln, ae, w in rws if ae == "taxiway"]
                rw = [ln.buffer(w / 2, cap_style="flat") for ln, ae, w in rws if ae == "runway"]
                R = unary_union(rw).intersection(clip) if rw else None
                if tw:
                    Tw = unary_union(tw).intersection(clip)
                    if R is not None:
                        Tw = Tw.difference(R)
                    mb.flat(Tw, 0.07, T["taxiway"], "asphalt", uv_scale=1 / 8)
                    yl = unary_union([ln.buffer(0.15, cap_style="flat") for ln, ae, w in rws if ae == "taxiway"]).intersection(Tw)
                    mb.flat(yl, 0.072, T["marking_y"], "marking", uv_scale=0.5)
                if R is not None:
                    mb.flat(R, 0.075, T["runway"], "asphalt", uv_scale=1 / 8)
                    dashes = []
                    for ln, ae, w in rws:
                        if ae != "runway":
                            continue
                        for d in _sample(ln, 60.0, 0.0, cbox.buffer(40)):
                            seg = shapely.ops.substring(ln, d, min(d + 30, ln.length))
                            if seg.length > 1:
                                dashes.append(seg.buffer(0.9, cap_style="flat"))
                        for s in (1, -1):  # side stripes
                            dashes.append(ln.offset_curve(s * (w / 2 - 1.5)).buffer(0.45, cap_style="flat"))
                    if dashes:
                        mb.flat(unary_union(dashes).intersection(R), 0.08, T["marking"], "marking", uv_scale=0.5)
    # flyovers and underpasses crossing this chunk
    for i in G.get("st_by_chunk", {}).get((cx, cz), []):
        structure_geometry(mb, G["structures"][i], cbox)
    # buildings (assigned by centroid, kept whole)
    for k in bkeys:
        p, t = G["buildings"][k]
        building(mb, k, p, t, G["looks"][G["bregion"][k]], tanks, details)
        h, wall, roofc, fam = G["_lodinfo"]
        wall_far = {"stone": srgb((196, 160, 104)), "tower": srgb((118, 140, 152))}.get(fam) or lod_col("facade", wall)
        lod.building(p, h, wall_far, lod_col("roof", roofc), fam)
    trees = G["trees_by_chunk"].get((cx, cz), [])
    car_ctx = G.get("_car")
    if car_ctx is not None:   # last pass: props added by buildings (charpais by doors), trees in the road
        G["_props"] = fix_props(car_ctx, G["_props"])
        trees = [t for t in trees if not car_ctx.intersects(Point(t[0], t[1]).buffer(0.6, quad_segs=2))]
    props = G["_props"]
    if G.get("sp_cut") is not None:           # nothing of the OSM street furniture inside a set piece
        props = [q for q in props if not G["sp_cut"].contains(Point(q[0], q[1]))]
    sps = G.get("sp_by_chunk", {}).get((cx, cz), [])
    for i, sp in sps:
        lod.building(sp["building"], sp["height"], srgb((196, 160, 104)), srgb((176, 168, 156)), "stone")
    if mb.empty() and not trees and not tanks and not details and not props and not sps:
        return None
    entry = {"x": cx, "z": cz, "file": f"chunks/{cx}_{cz}.glb", "tris": 0, "kb": 0, "_lod": lod.arrays()}
    if not mb.empty():
        out = OUT_DIR / "chunks" / f"{cx}_{cz}.glb"
        mb.write(out, MATERIALS, {})
        entry["tris"], entry["kb"] = mb.triangle_count(), out.stat().st_size // 1024
    else:
        entry["file"] = None
    # instances in chunk-local game coords (x east from the west edge, z south from the north edge)
    L = lambda e, n: (round(e - e0, 2), round(n1 - n, 2))
    inst = {
        "trees": [[*L(e, n), round(h, 1), kind, round(s, 3)] for e, n, h, kind, s in trees],
        "lights": [[*L(e, n), round(yaw, 3)] for e, n, yaw in lights],
        "tanks": [[*L(e, n), round(y, 2), round(r, 2), round(h, 2), c] for e, n, y, r, h, c in tanks],
        "details": [[*L(e, n), round(y, 2), round(yaw, 3), kind, *rest] for e, n, y, yaw, kind, *rest in details],
        "props": [[*L(e, n), round(y, 2), round(yaw, 3), kind] for e, n, y, yaw, kind in props],
        # set pieces: x, z, y (pavement top), yaw, scale, model anchor (x, y, z), index into manifest.setpieces
        "setpieces": [[*L(sp["e"], sp["n"]), 0.18, round(sp["yaw"], 4), round(sp["scale"], 4),
                       *[round(v, 5) for v in sp["anchor"]], i] for i, sp in sps],
    }
    if any(inst.values()):
        (OUT_DIR / "chunks" / f"{cx}_{cz}.json").write_text(json.dumps(inst, separators=(",", ":")))
        entry["inst"] = f"chunks/{cx}_{cz}.json"
        entry["trees"], entry["details"], entry["props"] = len(trees), len(details), len(props)
    return entry


# ----------------------------------------------------------------- trees
def place_trees(grid, cover, buildings, bregion, looks, areas, roads, osm_trees, coast, waters, runways=()):
    """Street trees, park trees, garden trees, palms near the sea. Returns {(cx, cz): [(e, n, h, kind, seed)]}."""
    rng = random.Random(42)
    cand = []  # (e, n, kind, h)
    for e, n, h in osm_trees:
        cand.append((e, n, 0, h or rng.uniform(6, 10)))
    for p, cls in areas:
        dens = {"park": 1 / 140, "grass": 1 / 600, "cemetery": 1 / 400, "mangrove": 1 / 90, "pitch": 0}.get(cls, 0)
        if not dens or p.area < 200:
            continue
        e0, n0, e1, n1 = p.bounds
        n_try = min(900, int(p.area * dens))
        xs, ys = np.random.default_rng(abs(int(e0 * 7 + n0))).uniform([e0, n0], [e1, n1], size=(n_try, 2)).T
        if n_try == 0:
            continue
        inside = shapely.contains_xy(p, xs, ys)
        for x, y in zip(xs[inside], ys[inside]):
            cand.append((x, y, 0, rng.uniform(5, 11) if cls != "mangrove" else rng.uniform(2.5, 4)))
    # grass tufts (kind 3) and bushes (kind 2) across green areas; capped and short-culled so the city stays light
    for p, cls in areas:
        if cls not in ("park", "grass", "cemetery", "mangrove") or p.area < 120:
            continue
        e0, n0, e1, n1 = p.bounds
        gd = {"park": 1 / 9.0, "grass": 1 / 22.0, "cemetery": 1 / 26.0, "mangrove": 1 / 24.0}[cls]
        ng = min(1500, int(p.area * gd))
        if ng > 0:
            gg = np.random.default_rng(abs(int(e0 * 11 + n0)) + 1)
            gx, gy = gg.uniform([e0, n0], [e1, n1], size=(ng, 2)).T
            for x, y in zip(gx[shapely.contains_xy(p, gx, gy)], gy[shapely.contains_xy(p, gx, gy)]):
                cand.append((x, y, 3, rng.uniform(0.7, 1.25)))
        bd = {"park": 1 / 150.0, "grass": 1 / 520.0, "cemetery": 1 / 240.0, "mangrove": 1 / 110.0}[cls]
        nb = min(220, int(p.area * bd))
        if nb > 0:
            bg = np.random.default_rng(abs(int(e0 * 13 + n0)) + 2)
            bx, by = bg.uniform([e0, n0], [e1, n1], size=(nb, 2)).T
            for x, y in zip(bx[shapely.contains_xy(p, bx, by)], by[shapely.contains_xy(p, bx, by)]):
                cand.append((x, y, 2, rng.uniform(0.8, 1.5)))
    # trees scattered over open land (backyards, plots, verges): this is most of Karachi\'s green from the air
    for rid, poly in looks["__boxes"]:
        dens = looks[rid]["openTrees"]
        e0, n0, e1, n1 = poly.bounds
        n_try = int(poly.area * dens)
        if n_try <= 0:
            continue
        g = np.random.default_rng(abs(int(e0 * 3 + n0)))
        xs, ys = g.uniform([e0, n0], [e1, n1], size=(n_try, 2)).T
        # clump them: half the samples are pulled towards a nearby earlier sample
        for i in range(1, n_try):
            if g.random() < 0.5:
                j = int(g.integers(0, i))
                xs[i] = xs[j] + g.normal(0, 6)
                ys[i] = ys[j] + g.normal(0, 6)
        for x, y in zip(xs, ys):
            cand.append((x, y, 0, rng.uniform(5, 10)))
    coast_u = unary_union(coast) if coast else None
    region_of = {}
    for ln, hw, w, oneway in roads:
        if hw in FOOT or hw in ("service", "track") or ln.length < 20:
            continue
        mid = ln.interpolate(0.5, normalized=True)
        # which region's look applies: nearest full region by containment of the midpoint
        look = looks["__default"]
        for rid, poly in looks["__boxes"]:
            if poly.contains(mid):
                look = looks[rid]
                break
        if rng.random() > look["streetTrees"]:
            continue
        near_sea = coast_u is not None and mid.distance(coast_u) < 350
        palm_p = 0.85 if near_sea else look["palms"]
        step = rng.uniform(11, 16)
        for d in np.arange(rng.uniform(0, step), ln.length, step):
            p, t = _frame(ln, d)
            left = np.array([-t[1], t[0]])
            for s in (1, -1):
                if rng.random() < 0.25:
                    continue
                q = p + left * s * (w / 2 + 1.8)
                kind = 1 if rng.random() < palm_p else 0
                cand.append((q[0], q[1], kind, rng.uniform(7, 12) if kind else rng.uniform(5, 10)))
    # garden trees around bungalow-sized houses (DHA / Clifton lots)
    for k, (p, t) in buildings.items():
        look = looks[bregion[k]]
        if p.area > 450 or rng.random() > look["bungalows"] * 0.9:
            continue
        c = p.centroid
        for _ in range(rng.randint(1, 2)):
            a = rng.uniform(0, 2 * math.pi)
            r = math.sqrt(p.area) * 0.5 + rng.uniform(2.5, 5)
            kind = 1 if rng.random() < look["palms"] else 0
            cand.append((c.x + math.cos(a) * r, c.y + math.sin(a) * r, kind, rng.uniform(5, 9)))
    if not cand:
        return {}
    arr = np.array([(e, n) for e, n, _, _ in cand])
    ok = shapely.contains_xy(cover, arr[:, 0], arr[:, 1])
    # not inside buildings, not on carriageways, not in water
    pts = shapely.points(arr)
    btree = STRtree([p for p, _ in buildings.values()])
    hit = btree.query(pts, predicate="intersects")
    ok[np.unique(hit[0])] = False
    car = [r for r in roads if r[1] not in FOOT]
    if car:
        rtree = STRtree([r[0] for r in car])
        idx, dist = rtree.query_nearest(pts, return_distance=True, all_matches=False)
        widths = np.array([car[j][2] for j in idx[1]])
        bad = dist < widths / 2 + 0.7
        ok[idx[0][bad]] = False
    blocked = [p for p, cls in areas if cls in ("apron", "parking", "pitch", "plaza", "sand")]
    blocked += [ln.buffer(w / 2 + 60) for ln, ae, w in runways]
    if blocked:
        btree2 = STRtree(blocked)
        hit = btree2.query(pts, predicate="intersects")
        ok[np.unique(hit[0])] = False
    for wpoly in waters:
        if wpoly is not None:
            ok &= ~shapely.contains_xy(wpoly, arr[:, 0], arr[:, 1])
    out = defaultdict(list)
    for i in np.nonzero(ok)[0]:
        e, n, kind, h = cand[i]
        out[grid.chunk_of(e, n)].append((e, n, h, kind, rng.random()))
    return out


# ------------------------------------------------------------- base tiles
def surf_band(sea, coast_lines, width=36.0):
    """Strip of sea along the shore; uv.x = distance to shore in metres (drives the foam shader)."""
    if sea is None or not coast_lines:
        return None, None
    coast = unary_union(coast_lines)
    band = coast.buffer(width).intersection(sea).buffer(0)
    if band.is_empty:
        return None, None
    return shapely.segmentize(band, 6.0), coast


def add_surf(mb, band, coast):
    from meshkit import triangulate
    for poly in polygons(band):
        verts, tris = triangulate(poly)
        if verts is None:
            continue
        x, z = mb._xz(verts)
        n = len(verts)
        pos = np.column_stack([x, np.full(n, 0.03), z])
        a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
        flip = np.cross(b - a, c - a)[:, 1] < 0
        tris = tris.copy()
        tris[flip] = tris[flip][:, [0, 2, 1]]
        dist = shapely.distance(shapely.points(verts), coast)
        uv = np.column_stack([dist, np.zeros(n)])
        mb.prim("surf").add(pos, np.tile([0.0, 1.0, 0.0], (n, 1)), uv, mb._rgba((255, 255, 255), n), tris)


def build_tiles(city_id, water, surf, coast, roads, cover, grid):
    """Write 1600 m base tiles for one city: water + surf everywhere, main roads outside `cover`."""
    results = []
    rtree = STRtree([r[0] for r in roads]) if roads else None
    geoms = [g for g in (water, surf) if g is not None] + [r[0] for r in roads]
    if not geoms:
        return results
    allb = unary_union([shapely.envelope(g) for g in geoms])
    e0, n0, e1, n1 = allb.bounds
    tx0, tx1 = math.floor(e0 / TILE), math.floor(e1 / TILE)
    tz0, tz1 = math.floor(-n1 / TILE), math.floor(-n0 / TILE)
    for tx in range(tx0, tx1 + 1):
        for tz in range(tz0, tz1 + 1):
            te0, tn1 = tx * TILE, -tz * TILE
            tb = box(te0, tn1 - TILE, te0 + TILE, tn1)
            mb = MeshBuilder((te0, tn1))
            if water is not None:
                w = water.intersection(tb)
                if not w.is_empty:
                    mb.flat(w, 0.0, T["water"], "water", uv_scale=1 / 40)
            if surf is not None:
                s = surf.intersection(tb)
                if not s.is_empty:
                    add_surf(mb, shapely.segmentize(s, 6.0), coast)
            if rtree is not None:
                near = [roads[i] for i in rtree.query(tb.buffer(20))]
                if near:
                    clip = tb.difference(cover) if cover is not None else tb
                    if not clip.is_empty:
                        M, m, F, S = road_parts(near, clip)
                        for geom, y, col in ((M, 0.09, "asphalt_main"), (m, 0.085, "asphalt")):
                            if geom is not None:
                                mb.flat(geom, y, T[col], "asphalt", uv_scale=1 / 6)
                        if S is not None:
                            mb.flat(S, 0.2, T["sidewalk"], "paving", uv_scale=1 / 3.9)
            if mb.empty():
                continue
            out = OUT_DIR / "tiles" / f"{tx}_{tz}.glb"
            mb.write(out, MATERIALS, {})
            results.append({"x": tx, "z": tz, "file": f"tiles/{tx}_{tz}.glb", "city": city_id,
                            "tris": mb.triangle_count()})
    return results


# ----------------------------------------------------------------- preview
def preview(path, cover, water, buildings, roads, bounds, px=2400):
    from PIL import Image, ImageDraw
    e0, n0, e1, n1 = bounds
    s = px / max(e1 - e0, n1 - n0)
    W, H = int((e1 - e0) * s) + 1, int((n1 - n0) * s) + 1
    im = Image.new("RGB", (W, H), (196, 182, 150))
    d = ImageDraw.Draw(im)
    tr = lambda c: [((x - e0) * s, (n1 - y) * s) for x, y in c]
    for p in polygons(water):
        d.polygon(tr(p.exterior.coords), fill=(44, 92, 140))
        for r in p.interiors:
            d.polygon(tr(r.coords), fill=(196, 182, 150))
    for ln, hw, w, *_ in roads:
        d.line(tr(ln.coords), fill=(60, 60, 64), width=max(1, int(w * s)))
    for p, _ in buildings:
        for q in polygons(p):
            d.polygon(tr(q.exterior.coords), fill=(230, 220, 200))
    for p in polygons(cover):
        d.line(tr(p.exterior.coords), fill=(220, 40, 40), width=2)
    im.save(path)


# -------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("regions", nargs="*", help="limit the build to these region ids (default: status build)")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 1))
    a = ap.parse_args()
    t0 = time.time()
    cfg = load_config()
    grid = Grid(cfg)

    regs = [(p, c, r) for p, c, r in iter_regions(cfg)
            if (r["id"] in a.regions if a.regions else r.get("status") == "build")]
    missing = [r["id"] for _, _, r in regs if not (OSM_DIR / f"{r['id']}.json").exists()]
    if missing:
        raise SystemExit(f"missing OSM data, run fetch.py first: {missing}")

    buildings, areas, roads, rails, runways, trees = {}, {}, {}, {}, {}, {}
    elevated = {}   # flyovers / overpasses (bridge) and underpasses (tunnel)
    levels, bregion = {}, {}
    looks = {"__default": dict(LOOK_DEFAULT), "__boxes": []}
    city_water = defaultdict(list)
    city_sea = defaultdict(list)
    city_coast = defaultdict(dict)
    city_roads = defaultdict(dict)
    full_boxes, manifest_regions = [], []
    for prov, city, reg in regs:
        full = reg.get("detail", "full") == "full"
        f = load_region(OSM_DIR / f"{reg['id']}.json", grid, roads_only=not full)
        bb = box(*grid.bbox_en(reg["bbox"]))
        sea = sea_polygons(list(f["coast"].values()), bb)
        if sea is not None:
            city_sea[city["id"]].append(sea)
        city_coast[city["id"]].update(f["coast"])
        city_water[city["id"]] += list(f["water"].values()) + list(f["waterways"].values())
        n_b = len(f["buildings"])
        if full:
            full_boxes.append(bb)
            looks[reg["id"]] = {**LOOK_DEFAULT, **reg.get("look", {})}
            looks["__boxes"].append((reg["id"], bb))
            for k, v in f["buildings"].items():
                if k not in buildings:
                    buildings[k] = v
                    levels[k] = city.get("defaultLevels", [3, 5])
                    bregion[k] = reg["id"]
            areas.update(f["areas"]); roads.update(f["roads"]); rails.update(f["rails"]); elevated.update(f["elevated"])
            runways.update(f["runways"]); trees.update(f["trees"])
        else:
            city_roads[city["id"]].update(f["roads"])
        ce, cn = bb.centroid.x, bb.centroid.y
        manifest_regions.append({
            "id": reg["id"], "name": reg["name"], "city": city["id"], "cityName": city["name"],
            "province": prov["id"], "provinceName": prov["name"], "detail": reg.get("detail", "full"),
            "center": [round(ce, 1), round(-cn, 1)],
            "bounds": [round(bb.bounds[0], 1), round(-bb.bounds[3], 1), round(bb.bounds[2], 1), round(-bb.bounds[1], 1)],
        })
        print(f"[build] {reg['id']}: {n_b} buildings, {len(f['roads'])} roads, {len(f['areas'])} areas, "
              f"{len(f['coast'])} coastline ways, sea={'yes' if sea is not None else 'no'}")

    # Trim empty land: a region only covers ground near its buildings, parks, beaches and airfield.
    masks = []
    for rid, bb in looks["__boxes"]:
        parts = [p.buffer(60, quad_segs=2) for k, (p, t) in buildings.items() if bregion[k] == rid]
        parts += [p.buffer(15, quad_segs=2) for p, cls in areas.values()
                  if cls in ("park", "pitch", "sand", "apron", "plaza", "grass", "parking") and p.intersects(bb)]
        parts += [ln.buffer(w / 2 + 60, cap_style="flat") for ln, ae, w in runways.values() if ln.intersects(bb)]
        if parts:
            m = unary_union(parts).buffer(-25, quad_segs=2).buffer(25, quad_segs=2)  # drop slivers, smooth edges
            masks.append(m.intersection(bb).simplify(4))
    cover = unary_union(masks) if masks else (unary_union(full_boxes) if full_boxes else Polygon())
    keep_ratio = cover.area / max(1.0, unary_union(full_boxes).area) if full_boxes else 1
    print(f"[build] trimmed to {cover.area / 1e6:.1f} km2 of city ({keep_ratio:.0%} of the district boxes)")
    # connector roads and sea only in a corridor around the districts
    corridor = cover.convex_hull.buffer(1500) if not cover.is_empty else None
    cities = set(city_water) | set(city_sea) | set(city_roads)
    seas = {c: unary_union(city_sea[c]).buffer(0) if city_sea[c] else None for c in cities}
    waters = {c: unary_union(city_water[c] + city_sea[c]).buffer(0) if (city_water[c] or city_sea[c]) else None
              for c in cities}

    # hand-placed hero models: trim the OSM buildings they replace (neighbours keep the rest of their footprint)
    spieces = SETP.load_all(ROOT / "world" / "setpieces.json", ROOT, OUT_DIR, roads, grid)
    sp_cut = unary_union([sp["footprint"].buffer(0.5) for sp in spieces]) if spieces else None
    clear_zones = [Point(sp["e"], sp["n"]).buffer(sp["clear"]) for sp in spieces if sp.get("clear")]
    if clear_zones:                                   # e.g. the Mazar's terraces mapped as "buildings"
        cz_all = unary_union(clear_zones)
        for k in [k for k, (p, t) in buildings.items() if cz_all.contains(p.representative_point())]:
            del buildings[k]
    if sp_cut is not None:
        for k in list(buildings):
            p, t = buildings[k]
            if not p.intersects(sp_cut):
                continue
            rest = [q for q in polygons(p.difference(sp_cut)) if q.area >= 30]
            if rest:
                buildings[k] = (max(rest, key=lambda q: q.area), t)
            else:
                del buildings[k]
    sp_by_chunk = defaultdict(list)
    for i, sp in enumerate(spieces):
        if not sp["landmark"]:                # landmarks are loaded once by the viewer, not per chunk
            sp_by_chunk[grid.chunk_of(sp["e"], sp["n"])].append((i, sp))

    keys, by_chunk = list(buildings), defaultdict(list)
    for k in keys:
        q = buildings[k][0].representative_point()
        if cover.contains(q):
            by_chunk[grid.chunk_of(q.x, q.y)].append(k)
    coast_all = [ln for c in cities for ln in city_coast[c].values()]
    t1 = time.time()
    trees_by_chunk = place_trees(grid, cover, buildings, bregion, looks, list(areas.values()), list(roads.values()),
                                 list(trees.values()), coast_all, list(waters.values()), list(runways.values()))
    opens = [(sp["e"], sp["n"], sp["open"]) for sp in spieces if sp.get("open")]
    if opens:                                         # open lawns near, thinned trees further out
        def keep(t):
            for e0, n0, r in opens:
                d = math.hypot(t[0] - e0, t[1] - n0)
                if d < r:
                    return False
                if d < r * 1.8 and t[4] > 0.35:
                    return False
            return True
        trees_by_chunk = {c: [t for t in ts if keep(t)] for c, ts in trees_by_chunk.items()}
    if sp_cut is not None:
        clear = sp_cut.buffer(1.0)
        trees_by_chunk = {c: [t for t in ts if not clear.contains(Point(t[0], t[1]))] for c, ts in trees_by_chunk.items()}
    print(f"[build] trees: {sum(len(v) for v in trees_by_chunk.values()):,} in {time.time() - t1:.0f}s")

    structures = road_structures(elevated, cover)
    if structures:
        decks = unary_union([st["foot"] for st in structures if st["kind"] == "bridge"])
        trenches = unary_union([st["foot"] for st in structures if st["kind"] == "tunnel"])
        trees_by_chunk = {c: [t for t in ts if not (decks.contains(Point(t[0], t[1])) or trenches.contains(Point(t[0], t[1])))]
                          for c, ts in trees_by_chunk.items()}
        print(f"[build] {sum(1 for st in structures if st['kind'] == 'bridge')} flyovers/bridges, "
              f"{sum(1 for st in structures if st['kind'] == 'tunnel')} underpasses")
    st_by_chunk = defaultdict(list)
    for i, st in enumerate(structures):
        e0_, n0_, e1_, n1_ = st["foot"].bounds
        for cx in range(grid.chunk_of(e0_, n1_)[0], grid.chunk_of(e1_, n0_)[0] + 1):
            for cz in range(grid.chunk_of(e0_, n1_)[1], grid.chunk_of(e1_, n0_)[1] + 1):
                if st["foot"].intersects(box(*grid.chunk_box_en(cx, cz))):
                    st_by_chunk[(cx, cz)].append(i)
    jobs = set(by_chunk) | set(trees_by_chunk) | set(sp_by_chunk) | set(st_by_chunk)
    for bb in full_boxes:
        e0, n0, e1, n1 = bb.bounds
        cx0, cz0 = grid.chunk_of(e0, n1)
        cx1, cz1 = grid.chunk_of(e1, n0)
        for cx in range(cx0, cx1 + 1):
            for cz in range(cz0, cz1 + 1):
                if cover.intersects(box(*grid.chunk_box_en(cx, cz))):
                    jobs.add((cx, cz))

    for sub in ("chunks", "tiles", "lod"):
        shutil.rmtree(OUT_DIR / sub, ignore_errors=True)
        (OUT_DIR / sub).mkdir(parents=True, exist_ok=True)

    state = {
        "grid": grid, "cover": cover, "buildings": buildings, "levels": levels, "bregion": bregion,
        "looks": {k: v for k, v in looks.items() if not k.startswith("__")},
        "look_boxes": looks["__boxes"], "prop_kinds": PROP_KINDS,
        "areas": list(areas.values()), "roads": list(roads.values()), "rails": list(rails.values()),
        "structures": structures,
        "runways": list(runways.values()), "trees_by_chunk": dict(trees_by_chunk),
        "sp_by_chunk": {c: [(i, {k: v for k, v in sp.items() if k != "footprint"}) for i, sp in v] for c, v in sp_by_chunk.items()},
        "sp_cut": sp_cut,
        "st_by_chunk": dict(st_by_chunk),
    }
    print(f"[build] {len(buildings)} buildings, {len(jobs)} chunks, {a.workers} workers")
    job_list = sorted((cx, cz, by_chunk.get((cx, cz), [])) for cx, cz in jobs)
    chunks = []
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(state,)) as ex:
        for i, r in enumerate(ex.map(build_chunk, job_list, chunksize=8)):
            if r:
                chunks.append(r)
            if (i + 1) % 400 == 0:
                print(f"[build]   {i + 1}/{len(job_list)} chunks")

    tiles = []
    for cid in cities:
        band, coast = surf_band(seas.get(cid), list(city_coast[cid].values()))
        wat = waters.get(cid)
        if corridor is not None:
            wat = wat.intersection(corridor) if wat is not None else None
            band = band.intersection(corridor) if band is not None else None
        croads = [r if corridor is None else (r[0].intersection(corridor), *r[1:])
                  for r in city_roads[cid].values() if corridor is None or r[0].intersects(corridor)]
        croads = [r for r in croads if not r[0].is_empty]
        tiles += build_tiles(cid, wat, band, coast, croads, cover, grid)

    # low-detail city: merge each chunk's far copy into one mesh per 1600 m tile
    lods = []
    if chunks:
        cx0, cz0 = min(c["x"] for c in chunks), min(c["z"] for c in chunks)
        nx = max(c["x"] for c in chunks) - cx0 + 1
        nz = max(c["z"] for c in chunks) - cz0 + 1
        per_tile = defaultdict(list)
        for c in chunks:
            arr = c.pop("_lod", None)
            if arr is None:
                continue
            tx, tz = (c["x"] * grid.chunk) // TILE, (c["z"] * grid.chunk) // TILE
            per_tile[(tx, tz)].append(((c["x"] - cx0) + (c["z"] - cz0) * nx,
                                       c["x"] * grid.chunk - tx * TILE, c["z"] * grid.chunk - tz * TILE, arr))
        for (tx, tz), parts in sorted(per_tile.items()):
            out = OUT_DIR / "lod" / f"{tx}_{tz}.glb"
            n = write_tile(out, parts)
            lods.append({"x": tx, "z": tz, "file": f"lod/{tx}_{tz}.glb", "tris": n, "kb": out.stat().st_size // 1024})
        print(f"[build] low-detail city: {len(lods)} tiles, {sum(l['tris'] for l in lods):,} tris, "
              f"{sum(l['kb'] for l in lods):,} KB")
    manifest = {
        "version": 3,
        "lods": lods,
        "lodGrid": {"cx0": cx0, "cz0": cz0, "nx": nx, "nz": nz} if chunks else None,
        "propKinds": PROP_KINDS,
        # underpass trenches: the viewer opens its ground plane over these (x = east, z = south)
        "trenches": [{"pts": [[round(x, 1), round(-y, 1)] for x, y in st["line"].coords], "r": round(st["w"] / 2 + 1.4, 1)}
                     for st in structures if st["kind"] == "tunnel"],
        "setpieces": [{"id": sp["id"], "file": sp["file"], **({"landmark": {
            "x": round(sp["e"], 2), "z": round(-sp["n"], 2), "y": 0.18, "yaw": round(sp["yaw"], 4),
            "scale": round(sp["scale"], 4), "anchor": [round(v, 5) for v in sp["anchor"]]}} if sp["landmark"] else {})}
            for sp in spieces],
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "credit": "© OpenStreetMap contributors",
        "grid": {"proj": cfg["grid"]["proj"], "chunkSize": grid.chunk, "tileSize": TILE,
                 "axes": "x = east, z = south, y = up, metres"},
        "regions": manifest_regions,
        "chunks": chunks,
        "tiles": tiles,
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=1))
    tris = sum(c["tris"] for c in chunks)
    print(f"[build] wrote {len(chunks)} chunks ({tris:,} tris, {sum(c.get('trees', 0) for c in chunks):,} trees), {len(tiles)} tiles in {time.time() - t0:.0f}s")

    if a.preview:
        for cid in cities:
            ws = waters[cid]
            rr = list(city_roads[cid].values()) + list(roads.values())
            allg = unary_union([g for g in [ws, cover] if g is not None and not g.is_empty])
            out = OUT_DIR / f"preview_{cid}.png"
            preview(out, cover, ws, list(buildings.values()), rr, allg.bounds)
            print(f"[build] preview -> {out}")


if __name__ == "__main__":
    main()
