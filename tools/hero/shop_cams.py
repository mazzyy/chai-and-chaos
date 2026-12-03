"""Add check cameras looking into shops with real 3D props to a layout.json (for tools/unreal/check/district_render.py).
  python tools/hero/shop_cams.py burns_road flyovers_mazar   -> cams named shop_<prop>, printed for JR_SHOTS"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WANT = ("sp-tea-stall", "sp-grocery-counter", "sp-mobile-cabinet", "sp-mithai-counter", "sp-cloth-shelf", "sp-pharmacy-counter")
for st in sys.argv[1:]:
    p = ROOT / "build/hero" / st / "layout.json"
    L = json.loads(p.read_text())
    cams = [c for c in L.get("cams", []) if not c["name"].startswith("shop_")]
    names = []
    for w in WANT:
        it = next((i for i in L.get("shops", []) if Path(i["glb"]).name.startswith(w)), None)
        if not it:
            continue
        a = math.radians(it["yaw"] + 90)                    # the way the prop's front looks (east, south)
        fe, fs = math.cos(a), math.sin(a)
        nm = "shop_" + w[3:].replace("-", "_")
        cams.append(dict(name=nm, pos=[it["e"] + fe * 4.2 + fs * .8, it["s"] + fs * 4.2 - fe * .8, it["y"] + 1.65],
                         target=[it["e"], it["s"], it["y"] + .8], lens=16))
        names.append(nm)
    L["cams"] = cams
    p.write_text(json.dumps(L))
    print(st, ",".join(names))
