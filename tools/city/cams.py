"""Street-level cameras for the city facades, chosen offline from the map (road surface, clear of buildings, looking at
a wall run that has new facades). Writes build/city/cams.json: [{name, pos [e, s, up], target [e, s, up], fov}].
  tools/.venv/bin/python tools/city/cams.py"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, Point

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "city"), str(ROOT / "tools" / "unreal")]
import walls as WL  # noqa: E402

# fast-travel places (JinnistanPlayerController Places[], metres east, south); Burns Road and Clifton left out
PLACES = {"saddar": (-2006.4, -1436.3), "empress": (-1438.7, -2096.1), "jamshed": (-1078.3, -4618.3),
          "seaview": (-580.2, 6574.1), "airport": (5443.4, -3506.5)}
R = 260

world = json.loads((WL.U / "world.json").read_text())
plan = json.loads((ROOT / "build" / "city" / "plan.json").read_text())
out = []
for place, (pe, ps) in PLACES.items():
    area = (pe - R, ps - R, pe + R, ps + R)
    names = {Path(c["file"]).stem for c in world["chunks"] if "file" in c and c["east"] < area[2] + 50 and c["east"] + 400 > area[0] - 50
             and c["south"] < area[3] + 50 and c["south"] + 400 > area[1] - 50}
    B = WL.load(world, names)
    polys = [b.poly for b in B.values()]
    foot = shapely.STRtree(polys)
    _, rtris = WL.road_geoms(world, names)
    road = shapely.unary_union(rtris).buffer(.05) if rtris else Point(0, 0).buffer(0)

    def free(p, q=None):
        if q is None:
            return road.contains(Point(*p)) and not any(polys[i].distance(Point(*p)) < 1.5 for i in foot.query(Point(*p).buffer(1.6)))
        g = LineString([tuple(p), tuple(q)])
        return not any(polys[i].intersects(g) for i in foot.query(g))

    runs = defaultdict(list)
    for us in plan["chunks"].values():
        for u in us:
            if area[0] < u[1] < area[2] and area[1] < u[2] < area[3]:
                runs[(round(u[4], 1), round(u[1] * math.cos(u[4]) - u[2] * math.sin(u[4]), 0))].append(u)
    picked = []
    for nm, kind, h, up, fov, along in (("street", "shop", 1.7, 4.5, 80, True), ("shops", "shop", 1.7, 3.2, 70, False),
                                        ("upper", "win", 1.7, 9.0, 75, False)):
        best = None
        for us in runs.values():
            k = sum(1 for u in us if f"_{kind}" in u[0])
            if k < 3:
                continue
            mid = np.mean([[u[1], u[2]] for u in us], 0)
            if any(np.hypot(*(mid - m)) < 25 for m in picked):
                continue
            th = us[0][4]
            n = np.array([math.cos(th), -math.sin(th)]); t = np.array([-n[1], n[0]])
            d = next((d for d in (14, 12, 10, 8, 6, 5, 4) if free(mid + n * d) and free(mid + n * .8, mid + n * d)), None)
            if d is None:
                continue
            for side in (-9, -6, -3, 0, 3, 6, 9):
                p = mid + n * d * .8 + t * side
                if free(p) and free(p, mid + n * .5):
                    sc = k + d * .5 - abs(side) * .1 - .01 * np.hypot(mid[0] - pe, mid[1] - ps)
                    if best is None or sc > best[0]:
                        best = (sc, mid, n, t, p, d)
                    break
        if best is None:
            print(f"{place} {nm}: no spot")
            continue
        _, mid, n, t, p, d = best
        tgt = mid + n * d * .5 + t * 40 if along else mid - t * ((p - mid) @ t) * .3
        out.append(dict(name=f"{place}_{nm}", pos=[round(p[0], 2), round(p[1], 2), h], target=[round(tgt[0], 2), round(tgt[1], 2), up], fov=fov))
        picked.append(mid)
    out.append(dict(name=f"{place}_aerial", pos=[pe - 90, ps + 110, 70], target=[pe, ps, 8], fov=60))
    print(place, [c["name"] for c in out if c["name"].startswith(place)])
(ROOT / "build" / "city" / "cams.json").write_text(json.dumps(out, indent=1))
print(len(out), "cameras")
