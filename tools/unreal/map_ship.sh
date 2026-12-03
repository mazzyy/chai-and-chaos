#!/bin/bash
# 3 Dec: zoomed-out map picture (T_MapUnderlay) + game build with AJinnistanPlayerController::UpdateMapUnderlay.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[map] $(date '+%H:%M') import"
bash tools/unreal/check/headless.sh /tmp/jinnistan_check/map_underlay_import.py map_underlay_import > /dev/null
grep "map-underlay\]" build/check/map_underlay_import.log | sed 's/.*LogPython: //'
grep -q "map-underlay\] ALL DONE" build/check/map_underlay_import.log || { echo "[map] IMPORT FAILED"; grep -iE "error|Traceback" build/check/map_underlay_import.log | head -8; exit 1; }
echo "[map] $(date '+%H:%M') tea-stall check render"
JR_BEFORE=1 JINNISTAN_STREET=flyovers_mazar bash tools/unreal/check/render.sh district_render.py ue_teastall_check "shop_grocery_counter,shop_tea_stall,shop_tea_stall" 200 | tail -1
pkill -f UnrealTraceServer; pkill -f CrashReportClient; sleep 5
echo "[map] $(date '+%H:%M') game build"
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_map.log 2>&1
grep -E "error:|COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_map.log | head -12
echo "[map] $(date '+%H:%M') done"
