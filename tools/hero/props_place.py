"""Clifton street props as instances (layout.json 'instances'): real-world size, standing on the ground, facing a direction.
TRELLIS models come out 1 m across, centred, front towards +z (south); the Blender kiosk is real size with its front to -z."""
import json, math, struct
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
PROPS = ROOT / "assets/staging/props"
# name: (measure, metres) - measure 'h' = height, 'l' = longest horizontal side
SPEC = {"cl-generator": ("l", 1.7), "cl-planter": ("h", 1.4), "cl-dustbin": ("h", 1.07), "cl-barrier": ("l", 2.4),
        "cl-gas-riser": ("h", 1.5), "cl-water-cooler": ("h", 1.45), "cl-street-sign": ("h", 2.7), "cl-bench": ("l", 1.8),
        "cl-ac-split": ("h", .7), "cl-kiosk": (None, 1.0), "cl-pavilion": ("l", 16.0)}
FRONT_NEG_Z = {"cl-kiosk"}
_box = {}


def box(name):
    if name not in _box:
        b = (PROPS / f"{name}.glb").read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
        a = next(a for a in j["accessors"] if a.get("type") == "VEC3" and "min" in a)
        nd = next((x for x in j.get("nodes", []) if "mesh" in x), {})
        s = np.array(nd.get("scale", [1, 1, 1])); t = np.array(nd.get("translation", [0, 0, 0]))
        _box[name] = (np.array(a["min"]) * s + t, np.array(a["max"]) * s + t)
    return _box[name]


def put(out, name, origin, p, face, ground=0.0, extra=1.0, lift=0.0):
    """p = (x, z) in the area's local metres, face = 2D direction (east, south) the front should look"""
    lo, hi = box(name)
    how, size = SPEC[name]
    sc = 1.0 if how is None else size / ((hi[1] - lo[1]) if how == "h" else max(hi[0] - lo[0], hi[2] - lo[2]))
    sc *= extra
    yaw = math.degrees(math.atan2(face[1], face[0])) + (90 if name in FRONT_NEG_Z else -90)
    out.append(dict(glb=str(PROPS / f"{name}.glb"), e=float(p[0] + origin[0]), s=float(p[1] + origin[1]), y=float(ground - lo[1] * sc + lift),
                    yaw=yaw, scale=float(sc), kind="prop"))
