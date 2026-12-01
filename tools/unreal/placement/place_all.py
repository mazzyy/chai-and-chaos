import unreal
from pathlib import Path
base = Path("/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad")
for f in ("place_buildings.py", "place_mazar.py"):
    p = base / f
    unreal.log(f"[place-all] running {f}")
    exec(compile(p.read_text(), str(p), "exec"), {"__name__": "__main__", "__file__": str(p)})
unreal.log("[place-all] done")
