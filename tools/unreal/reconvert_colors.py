"""Rewrite build/unreal/chunks and tiles from assets/game/world in place (colour fix) WITHOUT touching world.json.
export_for_unreal.main() deletes the whole export folder, including the compacted world.json: use this instead."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_for_unreal as e

m = json.loads((e.WORLD / "manifest.json").read_text())
n = 0
for kind, pre in (("chunks", "SM_Chunk"), ("tiles", "SM_Tile")):
    for c in m[kind]:
        if not c.get("file"):
            continue
        name = f"{pre}_{c['x']}_{c['z']}".replace("-", "m")
        dst = e.OUT / kind / f"{name}.glb"
        assert dst.exists(), dst
        e.convert_glb(e.WORLD / c["file"], dst, name)
        n += 1
print(f"reconverted {n}")
