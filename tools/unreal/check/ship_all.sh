#!/bin/bash
# Import the flyovers (+ front-row houses), refreshed Burns Road meshes, helicopter and bike; then back up, save and build.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
while pgrep -f "RunUAT|BuildCookRun|UnrealEditor" >/dev/null; do sleep 30; done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
for st in bike flyovers_clifton flyovers_airport flyovers_mazar burns_road; do
  echo "[all] $(date '+%H:%M') import $st"
  JINNISTAN_STREET=$st bash tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_$st > /dev/null
  grep -q "hero-import\] ALL DONE" build/check/imp_$st.log || { echo "[all] IMPORT FAILED: $st - stopping (level not touched)"; grep -E "appError|Assertion" build/check/imp_$st.log | head -3; exit 1; }
  echo "[all] $(date '+%H:%M') $st ok"
done
bash tools/unreal/check/flyover_ship.sh clifton,mazar,airport
