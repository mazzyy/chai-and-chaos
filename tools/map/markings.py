"""White road paint for the map chunks (used by build.py and remark.py).

  centre lines  dashed (3.5 m paint, 10 m step) on two-way roads at least 6.4 m wide, not on service roads
  edge lines    solid, 0.7 m inside the real edge of the tarmac, on main roads at least 10 m wide

Both stop short of every junction (a road node where three or more road arms meet), so no line runs across another
road. The two halves of a dual carriageway (two one-way ways side by side) get no lines in the middle where their
tarmac overlaps or comes within MEDIAN_MIN of each other; beside a real median the lines stay. Flyovers have no shared node with
the road below, so lines under a flyover are kept.
Coordinates: east / north metres (the map builder's frame)."""
import math
from collections import defaultdict

import numpy as np
import shapely
from shapely.geometry import Point, Polygon
from shapely.ops import substring, unary_union

HALF = 0.08          # half width of the paint (16 cm lines)


def A(g):
    """valid, areas only (repairs can leave stray lines and points, which overlay functions refuse)"""
    if g is None or g.is_empty:
        return Polygon()
    g = shapely.make_valid(g)
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    parts = [q for q in getattr(g, "geoms", []) if q.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(parts) if parts else Polygon()
EDGE_IN = 0.7        # edge line: distance inside the tarmac edge
MEDIAN_MIN = 0.3     # inner edge lines of a dual road stay only beside a real median (gap between the halves) this wide
DASH, STEP = 3.5, 10.0


def junctions(roads, foot):
    """[(point, radius)] for road nodes with three or more arms. The radius clears the paint of the crossing road:
    distance from the node to where the edge line of the widest arm meets the side of the second widest, plus 1 m."""
    deg, wid = defaultdict(float), defaultdict(list)
    for ln, hw, w, _ in roads:
        if hw in foot:
            continue
        cs = list(ln.coords)
        for i, (x, y) in enumerate(cs):
            k = (round(x, 1), round(y, 1))
            deg[k] += 1 if i in (0, len(cs) - 1) else 2
            wid[k].append(w)
    out = []
    for k, d in deg.items():
        if d >= 3:
            ws = sorted(wid[k], reverse=True)
            w1, w2 = ws[0], ws[1] if len(ws) > 1 else ws[0]
            out.append((Point(k), math.hypot(w2 / 2 + EDGE_IN, w1 / 2) + 1.0))
    return out


def centre_lines(roads, near, foot):
    parts = []
    for ln, hw, w, oneway in roads:
        if hw in foot or hw == "service" or w < 6.4 or oneway or ln.length < DASH:
            continue
        ds = np.arange(0.0, ln.length, STEP)
        keep = shapely.intersects(near, shapely.line_interpolate_point(ln, ds))
        for d in ds[keep]:
            seg = substring(ln, d, min(d + DASH, ln.length))
            if seg.length > 0.5:
                parts.append(seg.buffer(HALF, cap_style="flat"))
    return parts


def edge_lines(roads, near, car_big, main):
    """solid lines 0.7 m inside both sides of every main road, minus the parts lying on or next to another main road's
    tarmac (closer than MEDIAN_MIN): the inner sides of two dual-carriageway halves vanish where the halves overlap or
    touch, and stay beside a kerbed median. A line next to a merged service road stays.
    (car_big is not needed any more; kept so callers stay the same)"""
    mains = [r for r in roads if r[1] in main and r[2] >= 10]
    if not mains:
        return None
    flat = [ln.buffer(w / 2, cap_style="flat", join_style="round") for ln, hw, w, _ in mains]
    tree = shapely.STRtree(flat)
    out = []
    for i, (ln, hw, w, _) in enumerate(mains):
        if not ln.intersects(near.buffer(w)):
            continue
        sides = []
        for s in (1, -1):
            try:
                off = ln.offset_curve(s * (w / 2 - EDGE_IN), join_style="round")
            except Exception:
                continue
            if not off.is_empty:
                sides.append(off.buffer(HALF, cap_style="flat"))
        if not sides:
            continue
        g = A(unary_union(sides))
        others = [flat[k] for k in tree.query(g.buffer(EDGE_IN + MEDIAN_MIN)) if k != i]
        if others:
            g = A(g.difference(A(unary_union(others).buffer(EDGE_IN + MEDIAN_MIN, quad_segs=4)), grid_size=0.001))
        out.append(g)
    return A(unary_union(out)).intersection(near) if out else None


def edge_lines_tarmac(roads, near, car_big, main):
    """(previous rule, unused) paint strip along the tarmac edge, kept only where it is the side of a main road"""
    band = []
    for ln, hw, w, _ in roads:
        if hw in main and w >= 10 and ln.intersects(near):
            band.append(ln.buffer(w / 2 + 0.3, cap_style="flat").difference(ln.buffer(max(w / 2 - 1.6, 0.5), cap_style="flat")))
    if not band or car_big is None or car_big.is_empty:
        return None
    zone = unary_union(band).intersection(near)
    # close slits under 1.2 m and holes under 40 m2 between the halves of a road: no paint around tiny gaps
    closed = A(car_big).buffer(0.6, join_style="mitre").buffer(-0.6, join_style="mitre")
    closed = A(unary_union([Polygon(g.exterior, [h for h in g.interiors if Polygon(h).area > 40])
                                             for g in getattr(closed, "geoms", [closed]) if g.geom_type == "Polygon"]))
    outer = A(closed.buffer(-(EDGE_IN - HALF), join_style="mitre"))
    inner = A(closed.buffer(-(EDGE_IN + HALF), join_style="mitre"))
    strip = A(outer.difference(inner, grid_size=0.001))
    return A(strip.intersection(A(zone), grid_size=0.001))


def paint(roads, cbox, car, car_big, main, foot, min_area=0.25):
    """Markings polygon for one chunk. roads: [(line, highway, width, oneway)] near the chunk; car: tarmac of this
    chunk; car_big: tarmac around it (at least 30 m beyond the chunk, so edges at the chunk border are not painted)."""
    if car is None or car.is_empty:
        return None
    near = cbox.buffer(8)
    parts = centre_lines(roads, near, foot)
    e = edge_lines(roads, near, car_big if car_big is not None else car, main)
    if e is not None and not e.is_empty:
        e = A(e)
        parts.append(e)
    if not parts:
        return None
    mk = A(unary_union([A(q) for q in parts]))
    holes = [p.buffer(r, quad_segs=6) for p, r in junctions(roads, foot) if p.distance(near) < r]
    if holes:
        mk = A(mk.difference(A(unary_union(holes)), grid_size=0.001))
    mk = A(A(mk.intersection(A(car), grid_size=0.001)).intersection(cbox, grid_size=0.001))
    keep = [g for g in getattr(mk, "geoms", [mk]) if g.geom_type == "Polygon" and g.area >= min_area]
    return unary_union(keep) if keep else None
