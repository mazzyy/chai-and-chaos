#!/bin/bash
# Shops with real 3D props + map-building windows v2 (sharper atlas, rooms behind the glass), then renders + game build.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
NO_BUILD=1 NO_RENDER=1 bash tools/unreal/check/shops_ship.sh || exit 1
( while :; do touch tools/unreal/check/.hold_trellis; sleep 120; done ) & HOLD=$!
trap 'kill $HOLD 2>/dev/null; rm -f tools/unreal/check/.hold_trellis' EXIT
C="$HOME/UnrealBuild/Jinnistan/Content/Jinnistan"; BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_M_Facade_v1"
mkdir -p "$BK"; cp "$C/Materials/M_Facade.uasset" "$BK/" || { echo "[facade] backup failed"; exit 1; }
echo "[facade] $(date '+%H:%M') M_Facade v2 (backup $BK)"
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
bash tools/unreal/check/headless.sh /tmp/jinnistan_check/facade_v2.py facade_v2 > /dev/null
grep -q "facade-v2\] M_Facade rebuilt" build/check/facade_v2.log || { echo "[facade] FAILED"; grep -E "Error|error" build/check/facade_v2.log | head -5; cp "$BK/M_Facade.uasset" "$C/Materials/"; exit 1; }
grep -E "Failed to compile|error X|\[SM6\].*error" build/check/facade_v2.log | head -5
echo "[facade] $(date '+%H:%M') renders"
CAMS_BR=$(tools/.venv/bin/python -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/burns_road/layout.json'))['cams'] if c['name'].startswith('shop_')))")
CAMS_MZ=$(tools/.venv/bin/python -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/flyovers_mazar/layout.json'))['cams'] if c['name'].startswith('shop_')] + ['RashidMinhasN_side', 'UniversityRd_side', 'GulshanChowrangi_air', 'RashidMinhasS_under']))")
JR_BEFORE=1 JINNISTAN_STREET=burns_road bash tools/unreal/check/render.sh district_render.py ue_shops_burns "$CAMS_BR" 200 | tail -3
JR_BEFORE=1 JINNISTAN_STREET=flyovers_mazar bash tools/unreal/check/render.sh district_render.py ue_shops_mazar "$CAMS_MZ" 200 | tail -3
pkill -f UnrealTraceServer; pkill -f CrashReportClient; sleep 5
echo "[all] $(date '+%H:%M') game build"
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_shops.log 2>&1
grep -E "COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_shops.log
echo "[all] $(date '+%H:%M') done"
