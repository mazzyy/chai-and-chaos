"""Green valley plants and rocks from the Poly Haven CC0 downloads (assets/raw/forest/green, README there), prepared like
tools/city/forest_prep.py: one mesh per variant standing on y = 0, leaf cards with crown normals and colour bled into
the transparent texels. -> build/city/valley/meshes/VG_<role>_<n>.glb, assets.json, materials.json
  tools/.venv/bin/python tools/city/valley_prep.py"""
import json
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import forest_prep as FP  # noqa: E402
ROOT = FP.ROOT
SRC = ROOT / "assets" / "raw" / "forest" / "green"
OUT = ROOT / "build" / "city" / "valley" / "meshes"
# id -> (role, keep share of leaf islands, grow, merge variants, leaf tint)
PLAN = {"fern_02": ("fern", 1.0, 1.0, False, (1.75, 1.9, 1.35)),
        "shrub_02": ("bush", .8, 1.06, False, (1.15, 1.75, .95)),
        "rock_moss_set_01": ("rock", 1.0, 1.0, False, None),
        "rock_moss_set_02": ("rock", 1.0, 1.0, False, None),
        "boulder_01": ("boulder", 1.0, 1.0, True, None),
        "tree_stump_02": ("stump", 1.0, 1.0, True, None),
        "periwinkle_plant": ("flower", 1.0, 1.0, False, (1.4, 1.4, 1.4)),
        "grass_medium_01": ("grass", 1.0, 1.0, False, (1.35, 1.6, 1.0))}


def textures(id_, j, mat_name, alpha, tint):
    m = next(x for x in j["materials"] if x["name"] == mat_name)
    pb = m.get("pbrMetallicRoughness", {})
    img = lambda t: str((SRC / id_ / j["images"][j["textures"][t["index"]]["source"]]["uri"]).relative_to(ROOT)) if t else None
    d = dict(diff=img(pb.get("baseColorTexture")), arm=img(pb.get("metallicRoughnessTexture")), nor=img(m.get("normalTexture")), alpha=None,
             tint=list(tint) if alpha and tint else [1, 1, 1])
    if alpha:
        ex = sorted((SRC / id_ / "extra").glob("*.png"))
        ex = [e for e in ex if "alpha" in e.name or "opacity" in e.name] or ex
        d["alpha"] = str(ex[0].relative_to(ROOT)) if ex else None
        if d["alpha"]:
            FP.OUT = OUT                                     # bleed() writes next to OUT
            d["diff"] = FP.bleed(d["diff"], d["alpha"])
    return d


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("VG_*.glb"):
        f.unlink()
    rng = np.random.default_rng(11)
    info, tex, counters = {}, {}, {}
    for id_, (role, keep, grow, merge, tint) in PLAN.items():
        g = next((SRC / id_).glob("*.gltf"))
        j, acc = FP.load_gltf(g)
        groups = []
        for ni, name, mi, M in FP.nodes_world(j):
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
                a_mode = mat.get("alphaMode", "OPAQUE")
                has_alpha = a_mode in ("BLEND", "MASK") or (role == "flower")
                if has_alpha:
                    pos, nrm, uv, idx = FP.thin(pos, nrm, uv, idx, keep, grow, rng)
                prims.append(dict(pos=pos, nrm=nrm, uv0=uv, idx=idx, mat=mat["name"], alpha="MASK" if has_alpha else "OPAQUE"))
            groups.append((name, prims))
        if merge:
            groups = [(id_, [p for _, ps in groups for p in ps])]
        for gname, prims in groups:
            if role in ("fern", "bush", "flower"):
                FP.crown_normals(prims)
            P = np.concatenate([p["pos"] for p in prims])
            lo, hi = P.min(0), P.max(0)
            low = P[P[:, 1] < lo[1] + .25 * (hi[1] - lo[1]) + .02]
            base = np.array([np.median(low[:, 0]), lo[1], np.median(low[:, 2])])
            if role in ("rock", "boulder"):
                base[1] = lo[1] + .12 * (hi[1] - lo[1])          # sink rocks a little into the ground
            n = counters.get(role, 0); counters[role] = n + 1
            name = f"VG_{role}_{n}"
            w = FP.E.GLBWriter()
            w.mesh(name, [dict(pos=(p["pos"] - base).astype(np.float32), nrm=p["nrm"].astype(np.float32), uv0=p["uv0"].astype(np.float32),
                               idx=p["idx"].astype(np.uint32).ravel(), material=(p["mat"], {"doubleSided": p["alpha"] != "OPAQUE"})) for p in prims])
            w.write(OUT / f"{name}.glb")
            info[name] = dict(role=role, src=id_, node=gname, tris=int(sum(len(p["idx"]) for p in prims)), size=[round(float(x), 2) for x in (hi - lo)],
                              mats={p["mat"]: p["alpha"] for p in prims})
            for p in prims:
                tex[p["mat"]] = textures(id_, j, p["mat"], p["alpha"] != "OPAQUE", tint)
    (OUT.parent / "assets.json").write_text(json.dumps(info, indent=1))
    (OUT.parent / "materials.json").write_text(json.dumps(tex, indent=1))
    for k, v in info.items():
        print(f"{k:14s} {v['src']:18s} {v['tris']:7,} tris size {v['size']}")
    print(len(info), "meshes")


if __name__ == "__main__":
    main()
