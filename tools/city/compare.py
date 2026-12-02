"""Before / after sheet: tools/.venv/bin/python tools/city/compare.py <before round> <after round>
(rounds as written by tools/city/render.sh into build/check/city_<round>/<round>_<shot>.jpg)"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
A, B = sys.argv[1], sys.argv[2]
shots = ["shops", "street", "upper", "facade", "aerial"]
W, H = 800, 450
o = Image.new("RGB", (W * 2, H * len(shots) + 30), "white")
d = ImageDraw.Draw(o)
d.text((10, 8), "BEFORE (city buildings today)", fill="black")
d.text((W + 10, 8), "AFTER (3D facades, preview)", fill="black")
for i, s in enumerate(shots):
    for j, r in enumerate((A, B)):
        f = ROOT / "build" / "check" / f"city_{r}" / f"{r}_{s}.jpg"
        if f.exists():
            o.paste(Image.open(f).convert("RGB").resize((W, H)), (j * W, 30 + i * H))
out = ROOT / "build" / "check" / "city_compare.jpg"
o.save(out, quality=86)
print(out)
