"""Shared helpers for the map pipeline: config loading, the national grid, paths."""
import json
import math
from pathlib import Path

from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[2]
REGIONS_FILE = ROOT / "world" / "regions.json"
OSM_DIR = ROOT / "data" / "osm"
OUT_DIR = ROOT / "assets" / "game" / "world"


def load_config():
    return json.loads(REGIONS_FILE.read_text())


def iter_regions(cfg):
    """Yield (province, city, region) for every region in the config."""
    for prov in cfg["provinces"]:
        for city in prov["cities"]:
            for reg in city["regions"]:
                yield prov, city, reg


def find_region(cfg, region_id):
    for prov, city, reg in iter_regions(cfg):
        if reg["id"] == region_id:
            return prov, city, reg
    raise SystemExit(f"unknown region '{region_id}' (see world/regions.json)")


class Grid:
    """National game grid. Game coords: x = east (m), z = south (m), y = up."""

    def __init__(self, cfg):
        self.chunk = cfg["grid"]["chunkSize"]
        self._fwd = Transformer.from_crs("EPSG:4326", cfg["grid"]["proj"], always_xy=True)

    def en(self, lon, lat):
        """lon/lat -> (east, north) metres. Vectorised for numpy arrays."""
        return self._fwd.transform(lon, lat)

    def bbox_en(self, bbox):
        s, w, n, e = bbox
        xs, ys = self.en([w, e, w, e], [s, s, n, n])
        return min(xs), min(ys), max(xs), max(ys)

    def chunk_of(self, east, north):
        """Chunk index (cx, cz) of a point given in east/north metres."""
        return math.floor(east / self.chunk), math.floor(-north / self.chunk)

    def chunk_box_en(self, cx, cz):
        """Chunk square in east/north metres: (minE, minN, maxE, maxN)."""
        c = self.chunk
        return cx * c, -(cz + 1) * c, (cx + 1) * c, -cz * c
