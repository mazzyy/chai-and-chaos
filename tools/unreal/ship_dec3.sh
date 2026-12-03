#!/bin/bash
# 3 Dec build: real 3D shop props, map-building windows v2 (rooms behind the glass), petrol stations; renders; game build.
# Lives outside tools/unreal/check on purpose (the TRELLIS watchdog treats edits there as "Kiro busy").
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
NO_BUILD=1 NO_RENDER=1 bash tools/unreal/check/shops_ship.sh || exit 1
( while :; do touch tools/unreal/check/.hold_trellis; sleep 120; done ) & HOLD=$!
trap 'kill $HOLD 2>/dev/null; rm -f tools/unreal/check/.hold_trellis' EXIT
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
C="$HOME/UnrealBuild/Jinnistan/Content"
# --- windows v2
BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_M_Facade_v1"; mkdir -p "$BK"
cp "$C/Jinnistan/Materials/M_Facade.uasset" "$BK/" || { echo "[dec3] facade backup failed"; exit 1; }
echo "[dec3] $(date '+%H:%M') M_Facade v2 (backup $BK)"
bash tools/unreal/check/headless.sh /tmp/jinnistan_check/facade_v2.py facade_v2 > /dev/null
if grep -q "facade-v2\] M_Facade rebuilt" build/check/facade_v2.log; then echo "[dec3] facade ok"
else echo "[dec3] FACADE FAILED - old material put back"; cp "$BK/M_Facade.uasset" "$C/Jinnistan/Materials/"; fi
grep -E "Failed to compile|error X" build/check/facade_v2.log | head -5
# --- petrol stations
echo "[dec3] $(date '+%H:%M') petrol import"
JINNISTAN_STREET=petrol bash tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_petrol > /dev/null
if grep -q "hero-import\] ALL DONE" build/check/imp_petrol.log; then
  BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_before_petrol"; mkdir -p "$BK"
  rsync -a --exclude '._*' "$C/Jinnistan/Maps" "$BK/" && rsync -a --exclude '._*' "$C/__ExternalActors__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalActors/" && rsync -a --exclude '._*' "$C/__ExternalObjects__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalObjects/" || { echo "[dec3] BACKUP FAILED"; exit 1; }
  JINNISTAN_SAVE=1 bash tools/unreal/check/headless.sh /tmp/jinnistan_check/petrol_commit.py petrol_commit | grep -E "petrol-commit|district-place"
else echo "[dec3] PETROL IMPORT FAILED - stations left out"; fi
# --- renders (the saved level, nothing placed on top)
echo "[dec3] $(date '+%H:%M') renders"
PY=tools/.venv/bin/python
CAMS_BR=$($PY -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/burns_road/layout.json'))['cams'] if c['name'].startswith('shop_')))")
CAMS_MZ=$($PY -c "import json;print(','.join([c['name'] for c in json.load(open('build/hero/flyovers_mazar/layout.json'))['cams'] if c['name'].startswith('shop_')] + ['RashidMinhasN_side', 'UniversityRd_side', 'GulshanChowrangi_air', 'RashidMinhasS_under']))")

JR_BEFORE=1 JINNISTAN_STREET=burns_road bash tools/unreal/check/render.sh district_render.py ue_shops_burns "$CAMS_BR" 200 | tail -2
JR_BEFORE=1 JINNISTAN_STREET=flyovers_mazar bash tools/unreal/check/render.sh district_render.py ue_shops_mazar "$CAMS_MZ" 200 | tail -2
for g in saddar airport; do                              # stations are far apart: one small area per render
  CAMS=$($PY -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/petrolcam_$g/layout.json'))['cams']))")
  JR_BEFORE=1 JINNISTAN_STREET=petrolcam_$g bash tools/unreal/check/render.sh district_render.py ue_petrol_$g "$CAMS" 200 | tail -2
done
pkill -f UnrealTraceServer; pkill -f CrashReportClient; sleep 5
echo "[dec3] $(date '+%H:%M') game build"
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_dec3.log 2>&1
grep -E "COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_dec3.log
echo "[dec3] $(date '+%H:%M') done"
