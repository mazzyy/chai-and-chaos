#!/bin/bash
# Blender check render of the baked block: tools/city/render.sh <round-name> [build dir]
# (brighter sky than tools/hero/preview.py so walls in shade stay readable; a copy, the hero script is not touched)
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; D="${2:-$REPO/build/city/preview}"; OUT="$REPO/build/check/city_$1"; mkdir -p "$OUT"
sed -e 's/bg.inputs\[1\].default_value = .75/bg.inputs[1].default_value = 1.7/' -e 's/s.cycles.samples = 40/s.cycles.samples = 48/' "$REPO/tools/hero/preview.py" > /tmp/city_preview.py
python3 - <<'PY'
p = "/tmp/city_preview.py"; s = open(p).read()
s = s.replace('os.path.dirname(os.path.abspath(__file__)), "..", ".."', '"/Users/soomro/Desktop/Projects/GTA Pakistan"')
s = s.replace("TILE = dict(", "TILE = dict(louvre=.98, bamboo=.95, awning=1.5, shutterp=1.7, ")
s = s.replace("for m in bpy.data.materials: build(m)", "for m in bpy.data.materials:\n    try: build(m)\n    except Exception as ex: print('MATFAIL', m.name, ex)")
open(p, "w").write(s)
PY
/Applications/Blender.app/Contents/MacOS/Blender -b -P /tmp/city_preview.py -- "$D" "$OUT/$1" > "$OUT/blender.log" 2>&1
"$REPO/tools/.venv/bin/python" - "$OUT" <<'PY'
import glob, sys
from PIL import Image
fs = sorted(glob.glob(sys.argv[1] + "/*_*.jpg")); fs = [f for f in fs if not f.endswith("sheet.jpg")]
o = Image.new("RGB", (1600, 450 * ((len(fs) + 1) // 2)))
for i, x in enumerate(fs): o.paste(Image.open(x).resize((800, 450)), ((i % 2) * 800, (i // 2) * 450))
o.save(sys.argv[1] + "/sheet.jpg", quality=88); print(len(fs), "renders ->", sys.argv[1] + "/sheet.jpg")
PY
