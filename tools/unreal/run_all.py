"""One-shot setup inside Unreal: streamed Karachi level, modern look, weather. Run via
  UnrealEditor Jinnistan.uproject -ExecutePythonScript=".../tools/unreal/run_all.py"
or Tools > Execute Python Script. Each step logs with its own [jinnistan...] prefix."""
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
for name in ("import_world.py", "look_upgrade.py", "weather_setup.py"):
    path = HERE / name
    unreal.log(f"[jinnistan-run] {name}")
    exec(compile(path.read_text(), str(path), "exec"), {"__file__": str(path), "__name__": "__main__"})
unreal.log("[jinnistan-run] all steps done")
