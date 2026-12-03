"""Sharper facade atlas for the map buildings (same layout as T_FacadeAtlas: 5 x 5 cells, same families and order,
same RGBA mask: wall 0 / detail 85 / sign 170 / glass 255), cut again from the photos at 512 px cells instead of 256.
The glass is drawn by the material as rooms behind the windows (tools/unreal/facade_v2.py), so the photo's dark panes
only tint it. Uses Kiro's crops (tools/map/photo_facades.py) without changing them.

  tools/.venv/bin/python tools/hero/facade_atlas_v2.py   -> assets/staging/hero/tex/T_FacadeAtlas2.png (+ .json meta)
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/map"))
import photo_facades as PF  # noqa: E402

CELL, PAD = 512, 16
INNER = CELL - 2 * PAD
OUT = ROOT / "assets/staging/hero/tex"


def main():
    world = json.loads((ROOT / "build/unreal/world.json").read_text())
    fams = sorted(world["facadeAtlas"]["families"].items(), key=lambda kv: kv[1]["index"])
    tiles = []
    for name, f in fams:
        specs = PF.CROPS[name]
        assert len(specs) == f["count"], (name, len(specs), f["count"])
        for spec in specs:
            rgb, mask = PF.tile(spec, INNER)
            rgb, mask = rgb.transpose(Image.FLIP_TOP_BOTTOM), mask.transpose(Image.FLIP_TOP_BOTTOM)   # upright image
            rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=2))
            tiles.append(np.dstack([np.asarray(rgb), np.maximum(np.asarray(mask), 1)]))
    per = world["facadeAtlas"]["perRow"]
    assert per == math.ceil(math.sqrt(len(tiles)))
    atlas = np.zeros((CELL * per, CELL * per, 4), np.uint8)
    for i, t in enumerate(tiles):
        t = np.pad(t, ((PAD, PAD), (PAD, PAD), (0, 0)), mode="wrap")
        atlas[(i // per) * CELL:(i // per + 1) * CELL, (i % per) * CELL:(i % per + 1) * CELL] = t
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(atlas, "RGBA").save(OUT / "T_FacadeAtlas2.png")
    meta = dict(world["facadeAtlas"], cell=CELL, pad=PAD, size=CELL * per)
    (OUT / "T_FacadeAtlas2.json").write_text(json.dumps(meta))
    Image.fromarray(atlas[..., :3]).resize((1280, 1280)).save(ROOT / "assets/ref/previews/facade_atlas2.jpg", quality=85)
    print(f"{len(tiles)} cells -> {OUT / 'T_FacadeAtlas2.png'} ({CELL * per} px)")


if __name__ == "__main__":
    main()
