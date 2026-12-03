"""Karachi thorn forest assets from the Poly Haven CC0 models (assets/raw/forest/polyhaven, see README there).
Per model / variant -> build/city/forest/meshes/FR_<role>_<n>.glb, standing on y = 0 at the trunk (x, z = 0), metres,
x / z horizontal, y up (glTF), material slots named after the source material (Unreal: tools/unreal/forest_import.py).
Leaf cards are thinned (a share of whole leaf islands removed, the rest grown a little) so a tree costs a fraction of
the scan while the crown keeps its outline. Writes build/city/forest/assets.json (role, size, triangles, materials).
  tools/.venv/bin/python tools/city/forest_prep.py"""
import json
import math
import sys
from pathlib import Path
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "unreal"))
import export_for_unreal as E  # noqa: E402
SRC = ROOT / "assets" / "raw" / "forest" / "polyhaven"
OUT = ROOT / "build" / "city" / "forest" / "meshes"
# id -> (role, keep share of leaf islands, grow, variants to use (None = all), merge all nodes into one mesh)
PLAN = {
    "tree_small_02": ("kikar", .45, 1.22, None, True),
    "island_tree_02": ("mesquite", .5, 1.18, None, True),
    "island_tree_01": ("neem", .45, 1.2, None, True),
    "searsia_burchellii": ("thicket", .6, 1.12, None, False),
    "searsia_lucida": ("shrub", .7, 1.08, None, False),
    "wild_rooibos_bush": ("dryshrub", 1.0, 1.0, None, False),
    "grass_medium_02": ("drygrass", 1.0, 1.0, None, False),
    "dry_branches_medium_01": ("deadwood", 1.0, 1.0, None, False),
    "dead_tree_trunk_02": ("log", 1.0, 1.0, None, True),
    "namaqualand_boulder_02": ("rock", 1.0, 1.0, None, True),
    "namaqualand_boulder_03": ("rock", 1.0, 1.0, None, True),
    "namaqualand_boulder_05": ("rock", 1.0, 1.0, None, True),
}
CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def load_gltf(path):
    j = json.loads(path.read_text())
    bins = [(path.parent / b["uri"]).read_bytes() for b in j["buffers"]]
    def acc(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        n, c = a["count"], NC[a["type"]]
        dt = np.dtype(CT[a["componentType"]])
        off = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = v.get("byteStride", 0) or dt.itemsize * c
        raw = np.frombuffer(bins[v["buffer"]], np.uint8, count=stride * (n - 1) + dt.itemsize * c, offset=off)
        if stride == dt.itemsize * c:
            out = raw.view(dt).reshape(n, c)
        else:
            out = np.lib.stride_tricks.as_strided(raw, (n, c * dt.itemsize), (stride, 1)).copy().view(dt).reshape(n, c)
        if a.get("normalized"):
            out = out.astype(np.float32) / np.iinfo(dt).max
        return out.astype(np.float32) if dt != np.float32 and a["type"] != "SCALAR" else out
    return j, acc


def trs(n):
    M = np.eye(4)
    if "matrix" in n:
        return np.array(n["matrix"]).reshape(4, 4).T
    t, r, s = n.get("translation", [0, 0, 0]), n.get("rotation", [0, 0, 0, 1]), n.get("scale", [1, 1, 1])
    x, y, z, w = r
    R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    M[:3, :3] = R * np.array(s)[None, :]
    M[:3, 3] = t
    return M


def nodes_world(j):
    out = []
    def walk(i, P):
        n = j["nodes"][i]
        M = P @ trs(n)
        if "mesh" in n:
            out.append((i, n.get("name", f"n{i}"), n["mesh"], M))
        for c in n.get("children", []):
            walk(c, M)
    roots = j["scenes"][j.get("scene", 0)]["nodes"]
    for r in roots:
        walk(r, np.eye(4))
    return out


def thin(pos, nrm, uv, idx, keep, grow, rng):
    """keep a random share of whole connected islands (leaf cards), grow the kept ones about their centre"""
    if keep >= 1.0 and grow == 1.0:
        return pos, nrm, uv, idx
    nv = len(pos)
    e = np.concatenate([idx[:, [0, 1]], idx[:, [1, 2]]])
    g = coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), shape=(nv, nv))
    k, lab = connected_components(g, directed=False)
    sel = rng.random(k) < keep
    tri_keep = sel[lab[idx[:, 0]]]
    idx = idx[tri_keep]
    cen = np.zeros((k, 3)); cnt = np.bincount(lab, minlength=k).astype(float)
    for a in range(3):
        cen[:, a] = np.bincount(lab, weights=pos[:, a], minlength=k) / np.maximum(cnt, 1)
    pos = cen[lab] + (pos - cen[lab]) * grow
    used = np.unique(idx)
    remap = -np.ones(nv, np.int64); remap[used] = np.arange(len(used))
    return pos[used], nrm[used], uv[used], remap[idx]


# Karachi look: dusty olive leaves (multiplied in the material), dry grass colour map instead of the green one
LEAF_TINT = {"kikar": (1.0, .98, .80), "mesquite": (1.0, .98, .78), "neem": (.95, 1.0, .84), "thicket": (1.0, .96, .80),
             "shrub": (1.0, .96, .80), "dryshrub": (1.1, 1.05, 1.0), "drygrass": (1.05, 1.0, .95)}


def textures(id_, j, mat_name, alpha):
    m = next(x for x in j["materials"] if x["name"] == mat_name)
    pb = m.get("pbrMetallicRoughness", {})
    img = lambda t: str((SRC / id_ / j["images"][j["textures"][t["index"]]["source"]]["uri"]).relative_to(ROOT)) if t else None
    d = dict(diff=img(pb.get("baseColorTexture")), arm=img(pb.get("metallicRoughnessTexture")), nor=img(m.get("normalTexture")), alpha=None,
             tint=list(LEAF_TINT.get(PLAN[id_][0], (1, 1, 1))) if alpha else [1, 1, 1])
    if alpha:
        ex = sorted((SRC / id_ / "extra").glob("*alpha*.png"))
        d["alpha"] = str(ex[0].relative_to(ROOT)) if ex else None
        dry = sorted((SRC / id_ / "extra").glob("*dry_diff*.jpg"))
        if dry:
            d["diff"] = str(dry[0].relative_to(ROOT))
        if d["alpha"]:
            d["diff"] = bleed(d["diff"], d["alpha"])
    return d


def bleed(diff, alpha):
    """leaf colour pushed into the transparent texels (the scans are black there; mipmaps would darken every leaf edge)"""
    from PIL import Image
    from scipy import ndimage as nd
    out = OUT.parent / "tex" / (Path(diff).stem + "_bleed.jpg")
    if out.exists():
        return str(out.relative_to(ROOT))
    out.parent.mkdir(parents=True, exist_ok=True)
    c = np.asarray(Image.open(ROOT / diff).convert("RGB"), np.float32)
    a = np.asarray(Image.open(ROOT / alpha).convert("L").resize((c.shape[1], c.shape[0])), np.float32) / 255
    good = (a > .8) & (c.max(2) > 24)                     # the scans have a black fringe just inside the leaf edge
    good = nd.binary_erosion(good, iterations=2) | (good & (nd.uniform_filter(good.astype(np.float32), 5) > .9))
    i = nd.distance_transform_edt(~good, return_distances=False, return_indices=True)
    c = np.where(good[..., None], c, c[i[0], i[1]])
    Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).save(out, quality=92)
    return str(out.relative_to(ROOT))


def crown_normals(prims):
    """leaf vertices get normals pointing out of the crown (a squashed ball round the leaves' centre, tipped up), as the
    project's working foliage does (two-sided foliage with world-space vertex normals): per-card normals of the scans
    leave every card facing away from the sun black"""
    L = [p for p in prims if p["alpha"] != "OPAQUE"]
    if not L:
        return
    P = np.concatenate([p["pos"] for p in L])
    c = np.median(P, 0)
    ext = np.maximum(np.percentile(np.abs(P - c), 90, axis=0), .05)
    for p in L:
        d = (p["pos"] - c) / ext
        d[:, 1] = d[:, 1] * .6 + .35
        n = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6)
        p["nrm"] = n * .85 + p["nrm"] * .15 * np.sign(np.sum(p["nrm"] * n, axis=1, keepdims=True) + 1e-6)
        p["nrm"] /= np.maximum(np.linalg.norm(p["nrm"], axis=1, keepdims=True), 1e-6)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("FR_*.glb"):
        f.unlink()
    rng = np.random.default_rng(7)
    info, counters, tex = {}, {}, {}
    for id_, (role, keep, grow, only, merge) in PLAN.items():
        g = next((SRC / id_).glob("*.gltf"))
        j, acc = load_gltf(g)
        groups = []
        for ni, name, mi, M in nodes_world(j):
            prims = []
            for p in j["meshes"][mi]["primitives"]:
                at = p["attributes"]
                pos = acc(at["POSITION"]).astype(np.float64)
                pos = (np.column_stack([pos, np.ones(len(pos))]) @ M.T)[:, :3]
                nrm = acc(at["NORMAL"]).astype(np.float64) @ M[:3, :3].T if "NORMAL" in at else np.tile([0, 1.0, 0], (len(pos), 1))
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
                uv = acc(at["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in at else np.zeros((len(pos), 2))
                idx = acc(p["indices"]).reshape(-1, 3).astype(np.int64)
                mat = j["materials"][p["material"]]
                if mat.get("alphaMode") in ("BLEND", "MASK"):
                    pos, nrm, uv, idx = thin(pos, nrm, uv, idx, keep, grow, rng)
                prims.append(dict(pos=pos, nrm=nrm, uv0=uv, idx=idx, mat=mat["name"], alpha=mat.get("alphaMode", "OPAQUE")))
            groups.append((name, prims))
        if merge:
            groups = [(id_, [p for _, ps in groups for p in ps])]
        for gname, prims in groups:
            crown_normals(prims)
            P = np.concatenate([p["pos"] for p in prims])
            lo, hi = P.min(0), P.max(0)
            low = P[P[:, 1] < lo[1] + .25 * (hi[1] - lo[1]) + .05]            # the foot: centre of the lowest quarter
            base = np.array([np.median(low[:, 0]), lo[1], np.median(low[:, 2])])
            n = counters.get(role, 0); counters[role] = n + 1
            name = f"FR_{role}_{n}"
            w = E.GLBWriter()
            w.mesh(name, [dict(pos=(p["pos"] - base).astype(np.float32), nrm=p["nrm"].astype(np.float32), uv0=p["uv0"].astype(np.float32),
                               idx=p["idx"].astype(np.uint32).ravel(), material=(p["mat"], {"doubleSided": p["alpha"] != "OPAQUE"})) for p in prims])
            w.write(OUT / f"{name}.glb")
            tris = int(sum(len(p["idx"]) for p in prims))
            info[name] = dict(role=role, src=id_, node=gname, tris=tris, size=[round(float(x), 2) for x in (hi - lo)],
                              mats={p["mat"]: p["alpha"] for p in prims})
            for p in prims:                                   # textures per material (Blender preview + Unreal import)
                tex[p["mat"]] = textures(id_, j, p["mat"], p["alpha"] != "OPAQUE")
            print(f"{name:18s} {id_}:{gname[:24]:24s} {tris:9,} tris  size {np.round(hi - lo, 2)}")
    (OUT.parent / "assets.json").write_text(json.dumps(info, indent=1))
    (OUT.parent / "materials.json").write_text(json.dumps(tex, indent=1))
    print(f"{len(info)} meshes, {sum(v['tris'] for v in info.values()):,} triangles")


if __name__ == "__main__":
    main()
