"""Geometry builders and a minimal GLB (glTF 2.0 binary) writer.

Game coordinates: x = east, y = up, z = south, metres. Polygons come in as
shapely geometries in (east, north) metres; `origin` is subtracted so vertices
stay small (chunk-local) and float32-safe anywhere in Pakistan.
"""
import io
import json
import math
import struct

import mapbox_earcut as earcut
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import MultiPolygon, Polygon
from shapely.geometry.polygon import orient

FLOOR_H = 3.2   # metres per storey
BAY_W = 3.0     # metres per window bay


def srgb(c):
    """(r, g, b) 0-255 sRGB -> linear 0-255 for COLOR_0 (glTF vertex colours are linear)."""
    return tuple(int(round(((v / 255.0) ** 2.2) * 255)) for v in c)


def polygons(geom):
    """Flatten any shapely geometry into a list of non-empty Polygons."""
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    if hasattr(geom, "geoms"):
        out = []
        for g in geom.geoms:
            out += polygons(g)
        return out
    return []


def triangulate(poly):
    """Polygon (with holes) -> (verts Nx2 float64, tris Mx3 uint32) via earcut."""
    rings = [np.asarray(poly.exterior.coords)[:-1]] + [np.asarray(r.coords)[:-1] for r in poly.interiors]
    rings = [r for r in rings if len(r) >= 3]
    if not rings:
        return None, None
    verts = np.concatenate(rings).astype(np.float64)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    tris = earcut.triangulate_float64(verts, ends)
    if len(tris) == 0:
        return None, None
    return verts, np.asarray(tris, dtype=np.uint32).reshape(-1, 3)


class Prim:
    def __init__(self):
        self.pos, self.nrm, self.uv, self.col, self.idx = [], [], [], [], []
        self.ext = []  # optional per-vertex VEC3 written as the custom glTF attribute _FACADE
        self.n = 0

    def add(self, pos, nrm, uv, col, idx, ext=None):
        if ext is not None:
            fam, gfam, seed, *rest = ext  # uint8: family, ground family + 1, seed * 255, door bay + 1 (0 = none)
            door = int(rest[0]) + 1 if rest and rest[0] is not None and 0 <= rest[0] < 254 else 0
            v = np.array([fam, gfam + 1, int(seed * 255), door], np.uint8)
            self.ext.append(np.broadcast_to(v, (len(pos), 4)))
        self.pos.append(pos.astype(np.float32))
        self.nrm.append(nrm.astype(np.float32))
        self.uv.append(uv.astype(np.float32))
        self.col.append(col.astype(np.uint8))
        self.idx.append(idx.astype(np.uint32) + self.n)
        self.n += len(pos)

    def arrays(self):
        ext = np.ascontiguousarray(np.concatenate(self.ext)) if self.ext else None
        if ext is not None and len(ext) != self.n:
            raise ValueError("custom attribute must be given for every vertex of a primitive")
        return (np.concatenate(self.pos), np.concatenate(self.nrm), np.concatenate(self.uv),
                np.concatenate(self.col), np.concatenate(self.idx).ravel(), ext)


class MeshBuilder:
    """Collects triangles per material; writes one GLB with one mesh and one primitive per material."""

    def __init__(self, origin_en):
        self.ox, self.on = origin_en  # (east, north) of the local origin
        self.prims = {}

    def prim(self, mat):
        if mat not in self.prims:
            self.prims[mat] = Prim()
        return self.prims[mat]

    def _xz(self, en):
        en = np.asarray(en, dtype=np.float64)
        return en[:, 0] - self.ox, -(en[:, 1] - self.on)

    @staticmethod
    def _rgba(color, n):
        c = np.empty((n, 4), np.uint8)
        c[:, :3] = color
        c[:, 3] = 255
        return c

    # ------------------------------------------------------------------ flats
    def flat(self, geom, y, color, mat="ground", uv_scale=0.25):
        for poly in polygons(geom):
            verts, tris = triangulate(poly)
            if verts is None:
                continue
            x, z = self._xz(verts)
            n = len(verts)
            pos = np.column_stack([x, np.full(n, y), z])
            # earcut winding is arbitrary relative to our axes: make every face point up
            a, b, c = pos[tris[:, 0]], pos[tris[:, 1]], pos[tris[:, 2]]
            ny = np.cross(b - a, c - a)[:, 1]
            tris = tris.copy()
            flip = ny < 0
            tris[flip] = tris[flip][:, [0, 2, 1]]
            nrm = np.tile([0.0, 1.0, 0.0], (n, 1))
            # UVs relative to the local origin keep float32 precision, the fractional
            # offset of the origin keeps texture tiling continuous across chunks
            fu, fv = (self.ox * uv_scale) % 1.0, (self.on * uv_scale) % 1.0
            uv = np.column_stack([(verts[:, 0] - self.ox) * uv_scale + fu, (verts[:, 1] - self.on) * uv_scale + fv])
            self.prim(mat).add(pos, nrm, uv, self._rgba(color, n), tris)

    # ------------------------------------------------------------- extrusions
    def walls(self, poly, y0, y1, color, mat, facade_uv=True, facade=None):
        poly = orient(poly, 1.0)  # exterior CCW, holes CW (in east/north)
        for ring in [poly.exterior] + list(poly.interiors):
            en = np.asarray(ring.coords, dtype=np.float64)
            if len(en) < 4:
                continue
            a, b = en[:-1], en[1:]
            d = b - a
            seg = np.hypot(d[:, 0], d[:, 1])
            keep = seg > 1e-3
            a, b, d, seg = a[keep], b[keep], d[keep], seg[keep]
            if len(a) == 0:
                continue
            m = len(a)
            ax, az = self._xz(a)
            bx, bz = self._xz(b)
            # outward normal in game coords for a CCW exterior / CW hole: (dN, 0, dE)/len
            nx, nz = d[:, 1] / seg, d[:, 0] / seg
            pos = np.empty((m, 4, 3))
            pos[:, 0] = np.column_stack([ax, np.full(m, y0), az])
            pos[:, 1] = np.column_stack([bx, np.full(m, y0), bz])
            pos[:, 2] = np.column_stack([bx, np.full(m, y1), bz])
            pos[:, 3] = np.column_stack([ax, np.full(m, y1), az])
            nrm = np.repeat(np.column_stack([nx, np.zeros(m), nz])[:, None, :], 4, axis=1)
            if facade_uv:
                # whole bays per wall so windows never get cut in half
                bays = np.maximum(1, np.round(seg / BAY_W))
                u0 = np.concatenate([[0], np.cumsum(bays)[:-1]])
                u1 = u0 + bays
                v0, v1 = y0 / FLOOR_H, y1 / FLOOR_H
            else:
                u0 = np.concatenate([[0], np.cumsum(seg)[:-1]]) * 0.5
                u1 = u0 + seg * 0.5
                v0, v1 = y0 * 0.5, y1 * 0.5
            uv = np.empty((m, 4, 2))
            uv[:, 0] = np.column_stack([u0, np.full(m, v0)])
            uv[:, 1] = np.column_stack([u1, np.full(m, v0)])
            uv[:, 2] = np.column_stack([u1, np.full(m, v1)])
            uv[:, 3] = np.column_stack([u0, np.full(m, v1)])
            base = (np.arange(m) * 4)[:, None]
            tri = np.array([[0, 1, 2], [0, 2, 3]])
            idx = (base[:, None, :] + tri[None, :, :]).reshape(-1, 3)
            # make winding agree with the outward normal
            p = pos.reshape(-1, 3)
            fn = np.cross(p[idx[:, 1]] - p[idx[:, 0]], p[idx[:, 2]] - p[idx[:, 0]])
            want = nrm.reshape(-1, 3)[idx[:, 0]]
            flip = (fn * want).sum(1) < 0
            idx[flip] = idx[flip][:, [0, 2, 1]]
            self.prim(mat).add(p, nrm.reshape(-1, 3), uv.reshape(-1, 2), self._rgba(color, m * 4), idx, facade)

    def extrude(self, geom, y0, y1, wall_color, top_color, wall_mat, top_mat, facade_uv=True, facade=None, top_uv=1 / 6):
        for poly in polygons(geom):
            self.walls(poly, y0, y1, wall_color, wall_mat, facade_uv, facade)
            self.flat(poly, y1, top_color, top_mat, uv_scale=top_uv)

    def cylinder(self, e, n, y0, r, h, color, mat="prop", sides=10):
        a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
        ring = Polygon(np.column_stack([e + np.cos(a) * r, n + np.sin(a) * r]))
        self.extrude(ring, y0, y0 + h, color, color, mat, mat, facade_uv=False)

    # ----------------------------------------------------------------- props
    def box(self, e, n, y0, w, d, h, color, mat="prop", rot=0.0):
        c, s = math.cos(rot), math.sin(rot)
        hw, hd = w / 2, d / 2
        pts = [(-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd), (-hw, -hd)]
        ring = [(e + x * c - y * s, n + x * s + y * c) for x, y in pts]
        self.extrude(Polygon(ring), y0, y0 + h, color, color, mat, mat, facade_uv=False)

    # ------------------------------------------------------------------- GLB
    def wire(self, pts_eny, radius, color, mat="wire"):
        """A thin cable through points (east, north, y): two crossed ribbons, readable from any angle."""
        P = np.asarray(pts_eny, np.float64)
        x, z = self._xz(P[:, :2])
        q = np.stack([x, P[:, 2], z], 1)
        d = np.diff(q, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        side = np.cross(d, [0.0, 1.0, 0.0])
        side /= np.linalg.norm(side, axis=1, keepdims=True) + 1e-9
        side = np.vstack([side, side[-1:]])
        up = np.cross(side[:-1], d)
        up = np.vstack([up, up[-1:]])
        n = len(q)
        for off, nrm in ((side, up), (up, side)):
            pos = np.concatenate([q - off * radius, q + off * radius])
            k = np.arange(n - 1)
            tri = np.concatenate([np.stack([k, k + 1, k + n + 1], 1), np.stack([k, k + n + 1, k + n], 1)])
            self.prim(mat).add(pos, np.concatenate([nrm, nrm]), np.zeros((2 * n, 2)), self._rgba(color, 2 * n), tri)

    def empty(self):
        return not any(p.n for p in self.prims.values())

    def triangle_count(self):
        return int(sum(sum(len(i) for i in p.idx) for p in self.prims.values()))

    def write(self, path, materials, textures):
        """materials: name -> dict(color, texture?, roughness, metallic, doubleSided)
        textures: texture name -> PNG bytes."""
        blob = bytearray()
        views, accessors = [], []

        def add_view(data, target=None):
            while len(blob) % 4:
                blob.append(0)
            off = len(blob)
            blob.extend(data)
            v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
            if target:
                v["target"] = target
            views.append(v)
            return len(views) - 1

        def add_acc(arr, ctype, typ, target, normalized=False, minmax=False, stride=None):
            view = add_view(arr.tobytes(), target)
            if stride:
                views[view]["byteStride"] = stride
            a = {"bufferView": view, "componentType": ctype, "count": int(len(arr)), "type": typ}
            if normalized:
                a["normalized"] = True
            if minmax:
                a["min"] = arr.min(0).astype(float).tolist()
                a["max"] = arr.max(0).astype(float).tolist()
            accessors.append(a)
            return len(accessors) - 1

        gl_mats, mat_index, images, gl_tex = [], {}, [], []
        tex_index = {}
        prims = []
        for name, prim in self.prims.items():
            if prim.n == 0:
                continue
            spec = materials[name]
            if name not in mat_index:
                pbr = {"baseColorFactor": list(spec.get("color", (1, 1, 1, 1))),
                       "metallicFactor": spec.get("metallic", 0.0),
                       "roughnessFactor": spec.get("roughness", 0.9)}
                tname = spec.get("texture")
                if tname:
                    if tname not in tex_index:
                        iv = add_view(textures[tname])
                        images.append({"bufferView": iv, "mimeType": "image/png"})
                        gl_tex.append({"sampler": 0, "source": len(images) - 1})
                        tex_index[tname] = len(gl_tex) - 1
                    pbr["baseColorTexture"] = {"index": tex_index[tname]}
                m = {"name": name, "pbrMetallicRoughness": pbr}
                if spec.get("doubleSided"):
                    m["doubleSided"] = True
                gl_mats.append(m)
                mat_index[name] = len(gl_mats) - 1
            pos, nrm, uv, col, idx, ext = prim.arrays()
            attrs = {
                "POSITION": add_acc(pos, 5126, "VEC3", 34962, minmax=True),
                # KHR_mesh_quantization: int8 normals padded to 4 bytes
                "NORMAL": add_acc(np.pad(np.round(np.clip(nrm, -1, 1) * 127).astype(np.int8), ((0, 0), (0, 1))),
                                  5120, "VEC3", 34962, normalized=True, stride=4),
                "TEXCOORD_0": add_acc(uv, 5126, "VEC2", 34962),
                "COLOR_0": add_acc(col, 5121, "VEC4", 34962, normalized=True),
            }
            if ext is not None:
                attrs["_FACADE"] = add_acc(ext, 5121, "VEC4", 34962)
            prims.append({"attributes": attrs, "indices": add_acc(idx, 5125, "SCALAR", 34963),
                          "material": mat_index[name]})
        gltf = {
            "asset": {"version": "2.0", "generator": "pk-map-builder", "copyright": "© OpenStreetMap contributors (ODbL)"},
            "scene": 0, "scenes": [{"nodes": [0]}],
            "nodes": [{"name": path.stem, "mesh": 0}],
            "meshes": [{"primitives": prims}],
            "materials": gl_mats, "accessors": accessors, "bufferViews": views,
            "extensionsUsed": ["KHR_mesh_quantization"], "extensionsRequired": ["KHR_mesh_quantization"],
            "buffers": [{"byteLength": 0}],
        }
        if images:
            gltf["images"], gltf["textures"] = images, gl_tex
            gltf["samplers"] = [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]
        while len(blob) % 4:
            blob.append(0)
        gltf["buffers"][0]["byteLength"] = len(blob)
        js = json.dumps(gltf, separators=(",", ":")).encode()
        js += b" " * ((4 - len(js) % 4) % 4)
        total = 12 + 8 + len(js) + 8 + len(blob)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
            f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


def facade_texture(size=128):
    """One window bay x one storey, white base so vertex colour tints the wall."""
    im = Image.new("RGB", (size, size), (255, 255, 255))
    d = ImageDraw.Draw(im)
    s = size
    # Walls map v = height / FLOOR_H and glTF v=0 is the image's top row, so the
    # image is upside down on the wall: row 0 = floor level, last row = ceiling.
    d.rectangle([0, 0, s, int(s * 0.06)], fill=(205, 200, 192))  # floor slab line
    # window frame + glass
    d.rectangle([int(s * 0.22), int(s * 0.22), int(s * 0.78), int(s * 0.80)], fill=(150, 146, 140))
    d.rectangle([int(s * 0.26), int(s * 0.26), int(s * 0.74), int(s * 0.76)], fill=(62, 72, 86))
    d.line([int(s * 0.5), int(s * 0.26), int(s * 0.5), int(s * 0.76)], fill=(150, 146, 140), width=max(1, s // 40))
    # little sunshade over the window (very common on Karachi blocks)
    d.rectangle([int(s * 0.18), int(s * 0.80), int(s * 0.82), int(s * 0.86)], fill=(180, 176, 168))
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()
