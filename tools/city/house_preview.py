"""House showroom: every house type on its own plot behind a street (road, kerb, pavement), rendered in Blender
(tools/hero/preview.py) from across the road and from a raised corner. Saves only under build/city/houses/show/.
  tools/.venv/bin/python tools/city/house_preview.py [--types luxe,medit] [--sizes mid|all] [--seeds 1] [--tag r1]
  then: Blender -b -P tools/hero/preview.py -- build/city/houses/show/<tag> build/city/houses/show/<tag>/r"""
import argparse
import json
import math
import shutil
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import house_kit as HK  # noqa: E402
sys.path.insert(0, str(HK.ROOT / "tools" / "hero"))
import props_place as PP  # noqa: E402
E = HK.E if hasattr(HK, "E") else None
import export_for_unreal as EX  # noqa: E402
ROOT = HK.ROOT
ASSET = {"P:": ROOT / "build/unreal/props", "V:": ROOT / "build/hero/vehicles", "N:": ROOT / "build/hero/vegetation", "C:": ROOT / "assets/staging/props"}
NATURAL = {"P:SM_DoorWood": (1.3, 2.35), "P:SM_DoorCarved": (1.32, 2.7), "P:SM_DoorSteel": (1.24, 2.25), "P:SM_Door": (1.16, 2.35), "P:SM_Gate": (4.3, 2.6)}


def blender_yaw(fwd_es, front="x"):
    """Blender z rotation (degrees) that turns the model's front (+x, or +z for TRELLIS props) to fwd (east, south)"""
    fe, fs = fwd_es
    return math.degrees(math.atan2(-fs, fe)) if front == "x" else math.degrees(math.atan2(fe, fs))


def instances_for(att, O, t, n):
    """attachments (plot frame) -> preview.py instances (world east, south)"""
    out = []
    t, n = np.array(t), np.array(n)
    for a in att:
        pre, name = a["asset"][:2], a["asset"][2:]
        q = np.array(O) + t * a["u"] + n * a["v"]
        fwd = -n if not a.get("along") else t
        if pre == "C:":
            lo, hi = PP.box(name)
            how, size = PP.SPEC[name]
            sc = size / ((hi[1] - lo[1]) if how == "h" else max(hi[0] - lo[0], hi[2] - lo[2]))
            out.append(dict(glb=str(ASSET[pre] / f"{name}.glb"), e=float(q[0]), s=float(q[1]), y=float(a["y"] - lo[1] * sc), yaw=blender_yaw(fwd, "z"), scale=float(sc)))
            continue
        sc = 1.0
        if a["asset"] in NATURAL and "w" in a:
            nw, nh = NATURAL[a["asset"]]
            sc = min(a["w"] / nw, a["h"] / nh) if name == "SM_Gate" else a["h"] / nh
        if name in ("SM_Palm", "SM_Tree", "SM_Bush"):
            sc = a.get("size", 6.0)
        if pre == "N:":
            sc = a.get("size", .8)
        out.append(dict(glb=str(ASSET[pre] / f"{name}.glb"), e=float(q[0]), s=float(q[1]), y=float(a["y"]), yaw=blender_yaw(fwd), scale=float(sc)))
    return out


def street(m, x0, x1, s0):
    """road (8 m) + kerb + 2.5 m pavement in front of a plot whose street face is at south = s0 (houses south of it)"""
    up = np.array([0, 1.0, 0])
    def flat(mat, a, b, c, d, y, col, k=1.0):
        P = [np.array([a, y, c]), np.array([b, y, c]), np.array([b, y, d]), np.array([a, y, d])]
        m.quad(mat, P, up, [(p[0] * k, p[2] * k) for p in P], col, .7)
    flat("road", x0, x1, s0 - 10.6, s0 - 2.6, .09, HK.lin(255, 255, 255))
    flat("slabs", x0, x1, s0 - 2.6, s0, .26, HK.lin(214, 208, 196))
    P = [np.array([x0, .09, s0 - 2.6]), np.array([x1, .09, s0 - 2.6]), np.array([x1, .26, s0 - 2.6]), np.array([x0, .26, s0 - 2.6])]
    m.quad("kerb", P, np.array([0, 0, -1.0]), [(p[0], -p[1]) for p in P], HK.lin(196, 192, 182), .6)
    flat("dust", x0, x1, s0 - 14, s0 - 10.6, .05, HK.lin(206, 188, 150))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default=",".join(HK.TYPES))
    ap.add_argument("--sizes", default="mid")
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--tag", default="r1")
    ap.add_argument("--seed0", type=int, default=7)
    a = ap.parse_args()
    out = ROOT / "build" / "city" / "houses" / "show" / a.tag
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    inst, cams, info_all = [], [], {}
    k = 0
    for kind in a.types.split(","):
        sizes = HK.TYPES[kind][1]
        pick = sizes if a.sizes == "all" else [sizes[len(sizes) // 2]]
        for (W, D) in pick:
            for s_ in range(a.seeds):
                e0 = k * 120.0
                k += 1
                O = (e0, 0.0)
                m, info = HK.build(kind, W, D, a.seed0 + s_ * 101 + k, origin=O)
                st = HK.K.Mesh()
                street(st, e0 - 25, e0 + W + 25, 0.0)
                name = f"{kind}{s_}_{int(W)}"
                w = EX.GLBWriter()
                w.mesh(name, m.prims() + st.prims())
                w.write(out / f"H_{name}.glb")
                inst += instances_for(info["attach"], O, (1, 0), (0, 1))
                hv0 = info["foot"][2]
                cams.append(dict(name=f"{name}_front", pos=[e0 + W * .78, -9.2, 1.7], target=[e0 + W * .45, hv0 + 2, 3.6], lens=17))
                cams.append(dict(name=f"{name}_quarter", pos=[e0 + W + 7, -15, 10], target=[e0 + W * .5, hv0 + 3, 3.0], lens=22))
                info_all[name] = dict(kind=kind, W=W, D=D, tris=m.ntris(), foot=info["foot"], top=info["top"], attach=len(info["attach"]))
                print(f"[house-preview] {name}: {m.ntris():,} triangles, {len(info['attach'])} props")
    (out / "layout.json").write_text(json.dumps(dict(origin=[0, 0], line=[[0, 0], [1, 0]], instances=inst, cams=cams, preview_ground=True), indent=1))
    (out / "info.json").write_text(json.dumps(info_all, indent=1))


if __name__ == "__main__":
    main()
