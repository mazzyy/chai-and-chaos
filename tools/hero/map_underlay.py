"""Top-down picture of the whole city for the in-game map (zoomed out, World Partition has not streamed the buildings in,
so only the always-loaded road tiles showed). Drawn on the CPU from the map data, no Unreal / Blender:
  sand base, the sea (build/hero/sea_water.wkb), chunk ground (parks, paving, concrete), road tiles, markings,
  roofs in their own colours with a soft shadow to the south-east.
The game shows it on a plane just under the ground while the map is open; real 3D covers it wherever it is loaded.

  tools/.venv/bin/python tools/hero/map_underlay.py [--size 8192]
  -> assets/staging/map/T_MapUnderlay.png + .json (east0, south0, size_m: world metres the image covers, north up)
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/unreal"))
import export_for_unreal as e  # noqa: E402

U = ROOT / "build/unreal"
OUT = ROOT / "assets/staging/map"
SAND, SEA, SEA_EDGE = (194, 168, 124), (58, 104, 128), (92, 142, 160)
FLAT = {"sand": (198, 170, 126), "dirt": (168, 140, 104), "gravel": (160, 150, 136), "grass": (112, 134, 74),
        "paving": (166, 154, 138), "concrete": (150, 146, 138), "asphalt": (58, 58, 62), "marking": (226, 222, 210)}
ORDER = ["sand", "dirt", "gravel", "grass", "paving", "concrete", "asphalt", "marking"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--size", type=int, default=8192); a = ap.parse_args()
    W = json.loads((U / "world.json").read_text())
    tiles = [t for t in W["tiles"] if "file" in t]
    chunks = [c for c in W["chunks"] if "file" in c]
    E0 = min(min(t["east"] for t in tiles), min(c["east"] for c in chunks)) - 200
    S0 = min(min(t["south"] for t in tiles), min(c["south"] for c in chunks)) - 200
    E1 = max(max(t["east"] for t in tiles) + 1600, max(c["east"] for c in chunks) + 400) + 200
    S1 = max(max(t["south"] for t in tiles) + 1600, max(c["south"] for c in chunks) + 400) + 200
    side = max(E1 - E0, S1 - S0); N = a.size; mpp = side / N
    print(f"{side / 1000:.1f} km square, {mpp:.2f} m / px")
    px = lambda x, z: list(zip(((x - E0) / mpp).tolist(), ((z - S0) / mpp).tolist()))

    base = Image.new("RGB", (N, N), SAND)
    d = ImageDraw.Draw(base)
    sea = shapely.from_wkb((ROOT / "build/hero/sea_water.wkb").read_bytes())
    for g in getattr(sea, "geoms", [sea]):
        ext = np.asarray(g.exterior.coords)
        d.polygon(px(ext[:, 0], ext[:, 1]), fill=SEA)
        for h in g.interiors:
            hh = np.asarray(h.coords); d.polygon(px(hh[:, 0], hh[:, 1]), fill=SAND)
    # shoreline: a lighter band where the sea meets land
    m = np.asarray(base, np.int16); is_sea = (m == SEA).all(-1)
    edge = np.asarray(Image.fromarray((~is_sea * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    m[is_sea & edge] = SEA_EDGE; base = Image.fromarray(m.astype(np.uint8)); d = ImageDraw.Draw(base)

    layers = {k: [] for k in ORDER}; roofs = []
    def collect(item, roads_only=False):
        j, blob = e.read_glb(U / item["file"])
        for p in j["meshes"][0]["primitives"]:
            name = j["materials"][p["material"]]["name"]
            if name not in FLAT and name != "roof":
                continue
            P = e.accessor(j, blob, p["attributes"]["POSITION"]); I = e.accessor(j, blob, p["indices"]).reshape(-1, 3)
            Nn = e.accessor(j, blob, p["attributes"]["NORMAL"]) if "NORMAL" in p["attributes"] else None
            C = e.accessor(j, blob, p["attributes"]["COLOR_0"]) if "COLOR_0" in p["attributes"] else None
            if Nn is not None:
                I = I[np.abs(Nn[I].mean(1)[:, 1]) > .5]                     # top faces only (walls are lines from above)
            x = P[I][:, :, 0] + item["east"]; z = P[I][:, :, 2] + item["south"]; y = P[I][:, :, 1].max(1)
            if name == "roof":
                col = (C[I].mean(1)[:, :3] * 255) if C is not None else np.tile([205, 195, 180], (len(I), 1))
                roofs.append((x, z, y, col))
            else:
                layers[name].append((x, z, y))
    for t in tiles:
        collect(t)
    for i, c in enumerate(chunks):
        collect(c)
        if i % 50 == 0:
            print(f"  read {i}/{len(chunks)} chunks", flush=True)

    for name in ORDER:
        if not layers[name]:
            continue
        x = np.concatenate([l[0] for l in layers[name]]); z = np.concatenate([l[1] for l in layers[name]]); y = np.concatenate([l[2] for l in layers[name]])
        o = np.argsort(y)
        for k in o:
            d.polygon(px(x[k], z[k]), fill=FLAT[name])
        print(f"  {name}: {len(x)} triangles", flush=True)

    x = np.concatenate([r[0] for r in roofs]); z = np.concatenate([r[1] for r in roofs]); y = np.concatenate([r[2] for r in roofs])
    col = np.concatenate([r[3] for r in roofs])
    # shadow to the south-east, length ~0.45 x height, blurred and multiplied in
    sh = Image.new("L", (N, N), 0); ds = ImageDraw.Draw(sh)
    for k in range(len(x)):
        off = y[k] * .45
        ds.polygon(px(x[k] + off, z[k] + off), fill=110)
    sh = np.asarray(sh.filter(ImageFilter.GaussianBlur(1.2)), np.float32)[..., None] / 255
    img = (np.asarray(base, np.float32) * (1 - sh * .55)).astype(np.uint8)
    base = Image.fromarray(img); d = ImageDraw.Draw(base)
    o = np.argsort(y)                                                        # taller roofs drawn last
    for k in o:
        c = col[k] * (0.92 + 0.08 * min(y[k] / 30, 1))
        d.polygon(px(x[k], z[k]), fill=tuple(int(v) for v in np.clip(c * 1.08 + 8, 0, 255)))
    print(f"  roofs: {len(x)} triangles", flush=True)

    base = base.filter(ImageFilter.UnsharpMask(radius=1, percent=40, threshold=2))
    OUT.mkdir(parents=True, exist_ok=True)
    base.save(OUT / "T_MapUnderlay.png", optimize=False)
    (OUT / "T_MapUnderlay.json").write_text(json.dumps(dict(east0=E0, south0=S0, size_m=side, px=N, m_per_px=mpp)))
    base.resize((2048, 2048), Image.LANCZOS).save(ROOT / "assets/ref/previews/map_underlay.jpg", quality=85)
    print("->", OUT / "T_MapUnderlay.png", dict(east0=E0, south0=S0, size_m=side))


if __name__ == "__main__":
    main()
