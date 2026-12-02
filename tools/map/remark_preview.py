"""Top-down before / after pictures of the road paint (tools/map/remark.py), changes nothing.
Picks junctions of two main roads and dual carriageways (two one-way main roads side by side) automatically.
  tools/.venv/bin/python tools/map/remark_preview.py [n]   -> build/check/roadpaint/*.png + sheet.jpg"""
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Point, box

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "map"))
import build as BLD  # noqa: E402
import markings as MK  # noqa: E402
import remark as RM  # noqa: E402

OUT = ROOT / "build" / "check" / "roadpaint"
OUT.mkdir(parents=True, exist_ok=True)
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
X = RM.Ctx()
cs = X.cs
by_xz = {(c["x"], c["z"]): c for c in X.chunks}


def chunk_at(e, n):
    return by_xz.get(X.grid.chunk_of(e, n))


# junctions of two main roads and spots where two one-way main roads run side by side
main = [r for r in X.roads if r[1] in BLD.MAIN and r[2] >= 10]
spots = []
for p, rad in MK.junctions(X.roads, BLD.FOOT):
    arms = [r for r in main if r[0].distance(p) < .2]
    if len(arms) >= 3 and chunk_at(p.x, p.y) and X.car.get(X.grid.chunk_of(p.x, p.y)) is not None:
        if X.car[X.grid.chunk_of(p.x, p.y)].contains(p):
            spots.append(("junction", p.x, p.y))
one = [r for r in main if r[3]]
tree = shapely.STRtree([r[0] for r in one])
for i, r in enumerate(one):
    mid = r[0].interpolate(.5, normalized=True)
    for k in tree.query(mid.buffer(16)):
        o = one[k]
        if k != i and 4 < o[0].distance(mid) < 16 and r[0].length > 60 and o[0].length > 60:
            spots.append(("dual", mid.x, mid.y))
            break
picked = []
for kind in ("junction", "dual"):
    got = 0
    for k, e, n in spots:
        if k == kind and all(math.hypot(e - a, n - b) > 300 for _, a, b in picked) and chunk_at(e, n):
            picked.append((k, e, n)); got += 1
            if got >= N:
                break
if "--at" in sys.argv:                              # explicit spots: e,n;e,n (east / north metres)
    picked = [("spot", float(q.split(",")[0]), float(q.split(",")[1])) for q in sys.argv[sys.argv.index("--at") + 1].split(";")]
    OUT = OUT / "spots"; OUT.mkdir(exist_ok=True)
if "--chunks" in sys.argv:                          # explicit chunks: their centres, larger window
    picked = []
    for nm in sys.argv[sys.argv.index("--chunks") + 1].split(","):
        x, z = (int(v.replace("m", "-")) for v in nm.replace("SM_Chunk_", "").split("_"))
        e0, n0, e1, n1 = X.grid.chunk_box_en(x, z)
        picked.append(("chunk " + nm, (e0 + e1) / 2, (n0 + n1) / 2))
print("spots:", [(k, round(e), round(n)) for k, e, n in picked])
S, PX = (400.0 if "--chunks" in sys.argv else 90.0), 900       # window (m), pixels


def draw(e0, n0, polys_car, polys_old, polys_new, title):
    im = Image.new("RGB", (PX * 2 + 20, PX + 40), (255, 255, 255))
    win = box(e0 - S / 2, n0 - S / 2, e0 + S / 2, n0 + S / 2)
    for k, paint in enumerate((polys_old, polys_new)):
        pim = Image.new("RGB", (PX, PX + 40), (60, 66, 56))
        d = ImageDraw.Draw(pim)
        paint = [g.intersection(win) for g in paint]
        ox = 0
        T = lambda x, y: (ox + (x - e0 + S / 2) * PX / S, 40 + (n0 + S / 2 - y) * PX / S)
        for g in polys_car:
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "Polygon" and not q.is_empty:
                    m = Image.new("L", pim.size, 0); dm = ImageDraw.Draw(m)       # each shape with its own holes
                    dm.polygon([T(*c) for c in q.exterior.coords], fill=255)
                    for h in q.interiors:
                        dm.polygon([T(*c) for c in h.coords], fill=0)
                    pim.paste((78, 78, 80), (0, 0), m)
        for g in paint:
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "Polygon" and not q.is_empty and q.area > 0:
                    d.polygon([T(*c) for c in q.exterior.coords], fill=(240, 240, 232))
        d.text((10, 10), ("BEFORE  " if k == 0 else "AFTER  ") + title, fill=(255, 255, 255))
        im.paste(pim, (k * (PX + 20), 0))
    return im


files = []
for idx, (kind, e, n) in enumerate(picked):
    win = box(e - S / 2, n - S / 2, e + S / 2, n + S / 2)
    cars, olds, news = [], [], []
    for (cx, cz), c in by_xz.items():
        cb = box(*X.grid.chunk_box_en(cx, cz))
        if not cb.intersects(win):
            continue
        if X.car.get((cx, cz)) is not None:
            cars.append(X.car[(cx, cz)].intersection(win))
        mk, old = X.paint(c)
        olds += [g for g in old if g.intersects(win)]
        if mk is not None:
            news.append(mk.intersection(win))
    im = draw(e, n, cars, olds, news, f"{kind} at ({e:.0f}, {n:.0f})")
    f = OUT / f"{idx}_{kind.replace(' ', '_')}.png"
    im.save(f)
    files.append(f)
sheet = Image.new("RGB", (1820, 470 * len(files)), "white")
for i, f in enumerate(files):
    sheet.paste(Image.open(f).resize((1820, 470)), (0, i * 470))
sheet.save(OUT / "sheet.jpg", quality=88)
print("->", OUT / "sheet.jpg")
