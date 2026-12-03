"""Where do houses belong? Read-only survey of the ordinary city (Clifton and hero strips excluded).
Every built building is matched to its OSM footprint and tags, then classed:
  house_tag     OSM says house / bungalow / villa / terrace (incl. the misspelt 'bunglows')
  house_likely  untagged, 40-450 m2, at most 3 storeys tagged, no shop, in a row of similar footprints (planned housing)
  not_house     shops, flats, offices, schools, hospitals, worship, industry, big or tall blocks
Writes build/city/houses/survey.json (per building: chunk, key, class, area, levels, plot class, neighbourhood) and
survey_<region>.png maps.   tools/.venv/bin/python tools/city/house_survey.py"""
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Point
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dress_common as D  # noqa: E402
import walls as WL  # noqa: E402
OUT = D.ROOT / "build" / "city" / "houses"
HOUSE_TAGS = {"house", "detached", "semidetached_house", "bungalow", "bunglows", "villa", "terrace", "residential_house"}
NOT_HOUSE = {"apartments", "commercial", "retail", "office", "hotel", "hospital", "school", "university", "college", "mosque",
             "church", "temple", "religious", "industrial", "warehouse", "factory", "hangar", "terminal", "stadium",
             "public", "government", "civic", "train_station", "transportation", "garage", "garages", "shed", "kiosk", "service"}
# plot classes: covered area of a Karachi house is about 55-65 % of the plot
PLOTS = [(120, 100), (240, 200), (500, 418), (1000, 836), (2000, 1672)]       # (sq yd, m2)


def plot_class(area):
    plot = area / .6
    return min(PLOTS, key=lambda p: abs(math.log(p[1] / plot)))[0]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    W = D.World()
    resp = D.respect_zone(W)
    # OSM buildings of the built regions, in world metres (district shift of the chunk they fall in)
    osm, seen = [], set()
    by_xz = {(c["x"], c["z"]): c for c in W.chunks.values()}
    for prov, city, reg in D.C.iter_regions(W.cfg):
        if reg.get("status") != "build" or reg.get("detail", "full") != "full":
            continue
        for k, (p, t) in D.BLD.load_region(D.C.OSM_DIR / f"{reg['id']}.json", W.grid, roads_only=False)["buildings"].items():
            if k in seen:
                continue
            seen.add(k)
            rp = p.representative_point()
            c = by_xz.get(W.grid.chunk_of(rp.x, rp.y))
            if c is not None:
                osm.append((W.geom_to_world(c, p), t, reg["id"]))
    otree = shapely.STRtree([o[0] for o in osm])
    print(f"[survey] {len(osm):,} OSM buildings in the built chunks")
    todo = [c for c in W.chunks.values() if W.dressed(c)]
    rows = []
    for i, c in enumerate(todo):
        B = WL.load(W.w, {c["name"]})
        for key, b in B.items():
            if b.poly is None or b.poly.area < 6:
                continue
            fam = WL.FAMILIES[b.walls[0].fam] if b.walls else "?"
            hit = [k for k in otree.query(b.poly) if osm[k][0].intersects(b.poly)]
            best = max(hit, key=lambda k: osm[k][0].intersection(b.poly).area, default=None)
            t = osm[best][1] if best is not None else {}
            reg = (c.get("regions") or ["?"])[0]
            lv = t.get("building:levels")
            try:
                lv = float(lv) if lv is not None else None
            except ValueError:
                lv = None
            rows.append(dict(chunk=c["name"], key=[key[0], round(key[1], 6), key[2], list(key[3])], region=reg, fam=fam,
                             area=round(b.poly.area, 1), h=round(b.h, 1), levels=lv, tag=t.get("building", ""),
                             shop=any(w.shop for w in b.walls), named=bool(t.get("name")), amenity=t.get("amenity", ""),
                             place=t.get("addr:place") or t.get("addr:suburb") or "", street=t.get("addr:street", ""),
                             worship=bool(resp.intersects(b.poly.centroid)), cx=round(b.poly.centroid.x, 1), cy=round(b.poly.centroid.y, 1),
                             rect=rect_of(b.poly)))
        if i % 40 == 0:
            print(f"[survey] {i + 1}/{len(todo)} chunks, {len(rows):,} buildings", flush=True)
    # distance to the nearest main road (world metres): real shops line the main roads, not the inner lanes
    mains = []
    for c in todo:
        for ln, hw, w, ow, _ in W.chunk_roads(c, pad=0):
            if hw in D.BLD.MAIN:
                mains.append(ln.buffer(w / 2, cap_style="flat"))
    mt = shapely.STRtree(mains)
    for r in rows:
        q = Point(r["cx"], r["cy"])
        k = mt.query_nearest(q, max_distance=200)
        r["main_d"] = round(float(min(mains[i].distance(q) for i in k)), 1) if len(k) else 200.0
    # neighbourhood: similar footprints nearby = planned housing rows
    P = np.array([[r["cx"], r["cy"]] for r in rows])
    A = np.array([r["area"] for r in rows])
    from scipy.spatial import cKDTree
    T = cKDTree(P)
    for i, r in enumerate(rows):
        nb = [j for j in T.query_ball_point(P[i], 45) if j != i]
        r["similar"] = int(sum(1 for j in nb if .6 < A[j] / A[i] < 1.65))
        r["nb_shops"] = int(sum(1 for j in nb if rows[j]["shop"]))
        r["cls"] = classify(r)
        r["plot"] = plot_class(r["area"]) if r["cls"] != "not_house" else None
    (OUT / "survey.json").write_text(json.dumps(rows, separators=(",", ":")))
    report(rows)
    maps(rows)


def rect_of(poly):
    """oriented bounding rectangle: (long side, short side, fill ratio)"""
    r = poly.minimum_rotated_rectangle
    if r.geom_type != "Polygon":
        return [0, 0, 0]
    q = np.asarray(r.exterior.coords)
    a, b = np.hypot(*(q[1] - q[0])), np.hypot(*(q[2] - q[1]))
    return [round(max(a, b), 1), round(min(a, b), 1), round(poly.area / max(r.area, 1e-6), 2)]


def classify(r):
    tag = r["tag"]
    if r["worship"] or r["amenity"] or tag in NOT_HOUSE or r["fam"] == "tower":
        return "not_house"
    if r["region"] == "karachi-mazar" and r["place"] == "PECHS Block 2" and tag in ("", "yes", "house") \
            and 60 <= r["area"] <= 650 and (r["levels"] or 2) <= 3 and r["rect"][2] >= .55 and r["main_d"] > 14:
        return "house_old"                                       # PECHS: 1950s-80s houses; the shop flag there is dice, not data
    if r["shop"] or r["area"] > 1100 or r["area"] < 40 or (r["levels"] or 0) > 3 or r["rect"][2] < .55:
        return "not_house"
    if tag in HOUSE_TAGS:
        return "house_tag"
    if r["fam"] == "bungalow":
        return "house_fam"
    if r["area"] <= 450 and r["similar"] >= 4 and r["nb_shops"] <= 2 and r["region"] != "karachi-saddar":
        return "house_likely"
    return "not_house"


def report(rows):
    by = defaultdict(Counter)
    for r in rows:
        by[r["region"]][r["cls"]] += 1
    print("\n[survey] buildings by region and class")
    for reg, c in sorted(by.items()):
        print(f"  {reg:18s} total {sum(c.values()):6,}  " + "  ".join(f"{k} {v:,}" for k, v in sorted(c.items())))
    hs = [r for r in rows if r["cls"] != "not_house"]
    print(f"\n[survey] house candidates {len(hs):,}; currently built as:", dict(Counter(r["fam"] for r in hs)))
    print("[survey] plot classes (sq yd):", dict(sorted(Counter(r["plot"] for r in hs).items())))
    print("[survey] candidate storeys (tag):", dict(Counter(r["levels"] for r in hs).most_common(6)))
    print("[survey] candidate heights built: p10/p50/p90", np.percentile([r["h"] for r in hs], [10, 50, 90]).round(1).tolist())
    pl = Counter(r["place"] for r in hs if r["place"])
    print("[survey] neighbourhoods (addr:place):", pl.most_common(14))
    apt = [r for r in hs if r["fam"] in ("apartment", "block", "stone")]
    print(f"[survey] wrong today (house land built as flats/blocks): {len(apt):,}, heights p50 {np.median([r['h'] for r in apt]) if apt else 0:.1f} m")


def maps(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["region"]].append(r)
    col = {"house_tag": (40, 150, 60), "house_fam": (120, 190, 90), "house_likely": (230, 170, 40), "house_old": (190, 70, 60), "not_house": (170, 170, 176)}
    for reg, rs in by.items():
        xs, ys = [r["cx"] for r in rs], [r["cy"] for r in rs]
        x0, y0, x1, y1 = min(xs) - 30, min(ys) - 30, max(xs) + 30, max(ys) + 30
        s = 1400 / max(x1 - x0, y1 - y0)
        im = Image.new("RGB", (int((x1 - x0) * s) + 1, int((y1 - y0) * s) + 40), (250, 248, 244))
        d = ImageDraw.Draw(im)
        for r in rs:
            rad = max(1.2, math.sqrt(r["area"]) * s / 2)
            x, y = (r["cx"] - x0) * s, (r["cy"] - y0) * s + 40
            d.rectangle([x - rad, y - rad, x + rad, y + rad], fill=col[r["cls"]])
        c = Counter(r["cls"] for r in rs)
        d.text((10, 10), f"{reg}: " + "  ".join(f"{k} {v}" for k, v in sorted(c.items())) + "   (dark green = OSM house, light green = generator bungalow, orange = likely house, red = old PECHS house, grey = keep)", fill=(0, 0, 0))
        im.save(OUT / f"survey_{reg.replace('karachi-', '')}.png")


if __name__ == "__main__":
    main()
