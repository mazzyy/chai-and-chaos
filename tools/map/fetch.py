"""Download OpenStreetMap data for regions from Overpass and cache it in data/osm/.

Usage:
  tools/.venv/bin/python tools/map/fetch.py karachi-saddar karachi-clifton
  tools/.venv/bin/python tools/map/fetch.py --status build      # every region marked "build"
  tools/.venv/bin/python tools/map/fetch.py --force karachi-saddar

Data © OpenStreetMap contributors, ODbL.
"""
import argparse
import json
import math
import sys
import time

import requests

from common import OSM_DIR, find_region, iter_regions, load_config

ENDPOINTS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
UA = "pk-map-builder/0.1 (OSM to game map pipeline)"

FULL_QUERY = """
[out:json][timeout:90][maxsize:134217728][bbox:{bbox}];
(
  way["building"];
  relation["building"]["type"="multipolygon"];
  way["highway"];
  way["railway"~"^(rail|light_rail|narrow_gauge)$"];
  way["landuse"];
  relation["landuse"]["type"="multipolygon"];
  way["leisure"];
  relation["leisure"]["type"="multipolygon"];
  way["natural"];
  relation["natural"]["type"="multipolygon"];
  way["waterway"];
  relation["waterway"="riverbank"];
  way["aeroway"];
  way["amenity"="parking"];
  node["natural"="tree"];
);
out geom;
"""

ROADS_QUERY = """
[out:json][timeout:90][maxsize:134217728][bbox:{bbox}];
(
  way["highway"~"^(motorway|trunk|primary|secondary)(_link)?$"];
  way["natural"="coastline"];
  way["natural"="water"];
  relation["natural"="water"]["type"="multipolygon"];
);
out geom;
"""


def query(q, label):
    """POST one Overpass query with retries/backoff across endpoints."""
    delay = 10
    for attempt in range(10):
        url = ENDPOINTS[attempt % len(ENDPOINTS)]
        try:
            r = requests.post(url, data={"data": q}, headers={"User-Agent": UA}, timeout=200)
            if r.status_code == 200 and r.text.lstrip().startswith("{"):
                data = r.json()
                if "remark" in data and "error" in data["remark"].lower():
                    raise RuntimeError(data["remark"][:200])
                return data
            print(f"[fetch]   {label}: HTTP {r.status_code} from {url}")
        except Exception as ex:  # network errors, timeouts, bad JSON
            print(f"[fetch]   {label}: {ex}")
        time.sleep(delay)
        delay = min(delay * 2, 120)
    sys.exit(f"[fetch] {label}: giving up")


def fetch(reg, force=False):
    """Download a region in small tiles (public servers time out on big boxes), then merge."""
    out = OSM_DIR / f"{reg['id']}.json"
    if out.exists() and not force:
        print(f"[fetch] {reg['id']}: cached ({out.stat().st_size // 1024} KB)")
        return out
    full = reg.get("detail", "full") == "full"
    step = reg.get("fetchStep", 0.01 if full else 0.06)  # degrees per query tile (~1 km / ~6 km)
    tpl = FULL_QUERY if full else ROADS_QUERY
    s, w, n, e = reg["bbox"]
    ni, nj = max(1, math.ceil((n - s) / step - 1e-9)), max(1, math.ceil((e - w) / step - 1e-9))
    tdir = OSM_DIR / "tiles" / reg["id"]
    tdir.mkdir(parents=True, exist_ok=True)
    elements = {}
    for i in range(ni):
        for j in range(nj):
            ts, tw = s + i * (n - s) / ni, w + j * (e - w) / nj
            tn, te = s + (i + 1) * (n - s) / ni, w + (j + 1) * (e - w) / nj
            tf = tdir / f"{i}_{j}.json"
            if tf.exists() and not force:
                data = json.loads(tf.read_text())
            else:
                data = query(tpl.format(bbox=f"{ts:.6f},{tw:.6f},{tn:.6f},{te:.6f}"), f"{reg['id']} {i},{j}")
                tf.write_text(json.dumps(data))
                time.sleep(1)
            for el in data.get("elements", []):
                elements[(el["type"], el["id"])] = el
            print(f"[fetch] {reg['id']}: tile {i * nj + j + 1}/{ni * nj}, {len(elements)} elements")
    out.write_text(json.dumps({"elements": list(elements.values()), "bbox": reg["bbox"]}))
    print(f"[fetch] {reg['id']}: {len(elements)} elements -> {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("regions", nargs="*")
    ap.add_argument("--status", help="fetch every region with this status, e.g. build")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    regs = [find_region(cfg, r)[2] for r in a.regions]
    if a.status:
        regs += [r for _, _, r in iter_regions(cfg) if r.get("status") == a.status]
    if not regs:
        ap.error("name regions or use --status")
    for reg in regs:
        fetch(reg, a.force)
        time.sleep(2)


if __name__ == "__main__":
    main()
