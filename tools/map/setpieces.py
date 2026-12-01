"""Hand-placed hero models ("set pieces"), like GTA's landmark streets, on top of the OSM city.

world/setpieces.json lists them:
  {"id": "saddar3", "model": "assets/staging/setpieces/saddar3.glb", "front": "+z",
   "road": "w204400380", "at": 0.62, "side": "right", "width": 32, "setback": 2.5}

- model: game-ready GLB (tools/props/optimize.py output), any scale; its base plate is detected and sunk
  to pavement level.
- front: the model axis its street front faces (+x / -x / +z / -z, as the preview renders show).
- road / at / side: the OSM road (way key), where along it (0..1), and which side of it.
- width: real width of the street front in metres (sets the scale), or height: real height in metres.
  setback: metres from the road edge.
- landmark: true = always loaded and visible from anywhere (Mazar-e-Quaid, Empress Market), not per chunk.
- sit: "bottom" = the model's lowest point stands on the ground (a raised plinth stays raised) instead of
  sinking its base plate to pavement level.
- clear: metres = remove every OSM building within this radius of the centre entirely (not trimmed).
- open: metres = no generated trees within this radius (open lawns and sightlines, e.g. Bagh-e-Quaid).
- or "center": [lat, lon] + "heading": degrees the front faces (0 = north, 90 = east) for free placement.

The map builder trims OSM buildings, trees and props out of each footprint, adds a cheap block to the
low-detail city, and lists the piece in the chunk it stands in; the viewer loads it with that chunk.
"""
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "props"))
import render_preview  # noqa: E402

FRONT_AXIS = {"+x": (0, 1), "-x": (0, -1), "+z": (2, 1), "-z": (2, -1)}


def model_meta(path):
    """Bounding boxes (whole model and building part above the base plate) and the plate's top."""
    P, _, F, _ = render_preview.load(path)
    lo, hi = P.min(0), P.max(0)
    H = hi[1] - lo[1]
    # base plate top: the height in the bottom 20 % with the most upward-facing area
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    n = np.cross(b - a, c - a)
    area = np.linalg.norm(n, axis=1) / 2
    up = n[:, 1] / (2 * area + 1e-12) > 0.9
    y = (a[:, 1] + b[:, 1] + c[:, 1]) / 3
    low = up & (y < lo[1] + 0.2 * H)
    base = lo[1]
    if low.any():
        hist, edges = np.histogram(y[low], bins=40, range=(lo[1], lo[1] + 0.2 * H), weights=area[low])
        i = int(hist.argmax())
        base = float((edges[i] + edges[i + 1]) / 2)
    above = P[P[:, 1] > base + 0.03 * H]
    blo, bhi = (above.min(0), above.max(0)) if len(above) else (lo, hi)
    return {"min": lo.tolist(), "max": hi.tolist(), "base": base,
            "bmin": blo.tolist(), "bmax": bhi.tolist(), "height": float(hi[1] - base)}


def _xform(yaw, s, ox, oz):
    """local model (x, z) -> east/north offsets from the anchor point."""
    ce, sn = math.cos(yaw), math.sin(yaw)

    def f(x, z):
        x, z = (x - ox) * s, (z - oz) * s
        return x * ce + z * sn, x * sn - z * ce
    return f


def place(spec, meta, roads, grid):
    """-> dict(e, n, yaw, scale, anchor, footprint (plate, EN), building (EN), height_m)."""
    ax, sign = FRONT_AXIS[spec.get("front", "+z")]
    wax = 2 if ax == 0 else 0                       # the axis along the street front
    bmin, bmax = np.array(meta["bmin"]), np.array(meta["bmax"])
    s = spec["width"] / float(bmax[wax] - bmin[wax]) if "width" in spec else spec["height"] / meta["height"]
    ox, oz = float((bmin[0] + bmax[0]) / 2), float((bmin[2] + bmax[2]) / 2)
    front_off = (bmax[ax] - (ox if ax == 0 else oz)) if sign > 0 else ((ox if ax == 0 else oz) - bmin[ax])
    if "road" in spec:
        ln, hw, w, _ = roads[spec["road"]]
        d = spec.get("at", 0.5) * ln.length
        p0, p1 = ln.interpolate(max(0, d - 2)), ln.interpolate(min(ln.length, d + 2))
        t = np.array([p1.x - p0.x, p1.y - p0.y])
        t /= np.linalg.norm(t)
        left = np.array([-t[1], t[0]])
        nrm = left if spec.get("side", "left") == "left" else -left      # road -> buildings
        p = ln.interpolate(d)
        c = np.array([p.x, p.y]) + nrm * (w / 2 + spec.get("setback", 2.5) + front_off * s)
        face = -nrm                                                      # the front looks at the road
    else:
        lat, lon = spec["center"]
        c = np.array(grid.en(lon, lat))
        hd = math.radians(spec.get("heading", 0))
        face = np.array([math.sin(hd), math.cos(hd)])
    # yaw: local +X -> (cos, sin) east/north, local +Z -> (sin, -cos)
    fx = face if sign > 0 else -face
    yaw = math.atan2(fx[1], fx[0]) if ax == 0 else math.atan2(fx[0], -fx[1])
    f = _xform(yaw, s, ox, oz)
    mn, mx = np.array(meta["min"]), np.array(meta["max"])

    def rect(lo, hi):
        pts = [f(lo[0], lo[2]), f(hi[0], lo[2]), f(hi[0], hi[2]), f(lo[0], hi[2])]
        return Polygon([(c[0] + e, c[1] + n) for e, n in pts])
    return {"id": spec["id"], "e": float(c[0]), "n": float(c[1]), "yaw": yaw, "scale": s,
            "landmark": bool(spec.get("landmark")),
            "anchor": [ox, meta["min"][1] if spec.get("sit") == "bottom" else meta["base"], oz],
            "clear": float(spec.get("clear", 0)), "open": float(spec.get("open", 0)),
            "footprint": rect(mn, mx), "building": rect(bmin, bmax),
            "height": meta["height"] * s}


def load_all(cfg_path, root, out_dir, roads, grid):
    """Read the list, copy the models next to the world files, place them. Missing roads/models are skipped."""
    if not cfg_path.exists():
        return []
    specs = json.loads(cfg_path.read_text())
    dst = out_dir / "setpieces"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True, exist_ok=True)
    placed = []
    for spec in specs:
        src = root / spec["model"]
        if not src.exists() or ("road" in spec and spec["road"] not in roads):
            print(f"[setpiece] {spec['id']}: skipped (missing {'model' if not src.exists() else 'road ' + spec['road']})")
            continue
        # measure the uncompressed bake optimize.py keeps (same geometry as the compressed game file)
        baked = root / "assets" / "raw" / f"{Path(spec['model']).stem}.baked.glb"
        meta = model_meta(baked if baked.exists() else src)
        sp = place(spec, meta, roads, grid)
        shutil.copy(src, dst / f"{spec['id']}.glb")
        sp["file"] = f"setpieces/{spec['id']}.glb"
        placed.append(sp)
        print(f"[setpiece] {spec['id']}: {sp['building'].area:.0f} m2, {sp['height']:.1f} m high, scale {sp['scale']:.1f}, "
              f"yaw {math.degrees(sp['yaw']):.0f} deg")
    return placed
