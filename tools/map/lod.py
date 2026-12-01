"""Low-detail city (HLOD) for distant areas, like the far LODs of open-world games.

Every chunk also gets a cheap copy of itself: building blocks (simplified footprint, walls + roof, one
colour each), main roads and parks. The copies of all chunks in a 1600 m tile are merged into one mesh,
one material and one draw call. Each vertex remembers its chunk (_CHUNK), so the viewer hides the
low-detail copy of exactly the chunks whose full detail has loaded (a small mask texture, see
src/world/lod.js) and the two never overlap.

No normals and no UVs: the viewer shades faces flat and paints windows from world position.
"""
import json
import struct

import numpy as np
from shapely.geometry import MultiPolygon, Polygon

from meshkit import triangulate

FAM_CODE = {"apartment": 1, "stone": 2, "block": 3, "tower": 4, "bungalow": 5}


def _polys(g):
    if g is None or g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    if isinstance(g, MultiPolygon):
        return list(g.geoms)
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)]


class LodBuilder:
    """Collects low-detail geometry in chunk-local game coords (x east of the chunk's west edge,
    z south of its north edge, y up), the same frame as the chunk GLB."""

    def __init__(self, origin_en):
        self.e0, self.n1 = origin_en
        self.v, self.c, self.i = [], [], []
        self.nv = 0

    def _xz(self, xy):
        xy = np.asarray(xy, np.float64)
        return xy[:, 0] - self.e0, self.n1 - xy[:, 1]

    def _add(self, pos, col, tris):
        self.v.append(np.asarray(pos, np.float32))
        self.c.append(np.repeat(np.asarray(col, np.uint8)[None], len(pos), 0))
        self.i.append(np.asarray(tris, np.uint32) + self.nv)
        self.nv += len(pos)

    def flat(self, geom, y, rgb, tol=2.0, min_area=40.0):
        for p in _polys(geom.simplify(tol, preserve_topology=True) if geom is not None and not geom.is_empty else None):
            if p.area < min_area:
                continue
            verts, tris = triangulate(p)
            if len(tris) == 0:
                continue
            x, z = self._xz(verts)
            self._add(np.stack([x, np.full_like(x, y), z], 1), (*rgb, 0), tris)

    def building(self, poly, h, wall, roof, fam):
        parts = _polys(poly.simplify(0.8, preserve_topology=True))
        if not parts:
            return
        p = max(parts, key=lambda q: q.area)
        if p.area < 6:
            return
        code = FAM_CODE.get(fam, 1)
        wall_c = tuple(int(v * 0.92) for v in wall)
        for ring in [p.exterior, *p.interiors]:
            xy = np.asarray(ring.coords)[:-1]
            n = len(xy)
            if n < 3:
                continue
            x, z = self._xz(xy)
            pos = np.concatenate([np.stack([x, np.zeros(n), z], 1), np.stack([x, np.full(n, h), z], 1)])
            k = np.arange(n)
            k1 = (k + 1) % n
            tris = np.concatenate([np.stack([k, k1, k1 + n], 1), np.stack([k, k1 + n, k + n], 1)])
            self._add(pos, (*wall_c, code), tris)
        verts, tris = triangulate(p)
        if len(tris):
            x, z = self._xz(verts)
            self._add(np.stack([x, np.full_like(x, h), z], 1), (*roof, 0), tris)

    def arrays(self):
        if not self.v:
            return None
        return np.concatenate(self.v), np.concatenate(self.c), np.concatenate(self.i)


def write_tile(path, parts):
    """parts: [(chunk_id, offset_x, offset_z, (pos, col, idx))] -> one GLB, positions tile-local."""
    P, C, I, K = [], [], [], []
    base = 0
    for cid, ox, oz, (pos, col, idx) in parts:
        q = pos.copy()
        q[:, 0] += ox
        q[:, 2] += oz
        P.append(q)
        C.append(col)
        I.append(idx + base)
        K.append(np.full(len(q), cid, np.uint16))
        base += len(q)
    P, C, I, K = np.concatenate(P), np.concatenate(C), np.concatenate(I), np.concatenate(K)
    bufs, views, accs = [], [], []

    def add(arr, ctype, typ, target, normalized=False, minmax=False):
        data = np.ascontiguousarray(arr).tobytes()
        off = sum(len(b) for b in bufs)
        bufs.append(data + b"\0" * ((4 - len(data) % 4) % 4))
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), "target": target})
        a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(arr), "type": typ}
        if normalized:
            a["normalized"] = True
        if minmax:
            a["min"], a["max"] = arr.min(0).tolist(), arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1

    pi = add(P, 5126, "VEC3", 34962, minmax=True)
    ci = add(C, 5121, "VEC4", 34962, normalized=True)
    ki = add(K, 5123, "SCALAR", 34962)
    ii = add(I.reshape(-1), 5125, "SCALAR", 34963)
    blob = b"".join(bufs)
    j = {
        "asset": {"version": "2.0", "generator": "tools/map/lod.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "lod"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": pi, "COLOR_0": ci, "_CHUNK": ki}, "indices": ii, "material": 0}]}],
        "materials": [{"name": "lod", "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.9}, "doubleSided": True}],
        "accessors": accs, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(j, separators=(",", ":")).encode()
    js += b" " * ((4 - len(js) % 4) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    return len(I)
