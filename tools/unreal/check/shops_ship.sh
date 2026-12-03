#!/bin/bash
# Real 3D shop props into the game: after the TRELLIS queue, regenerate Burns Road + flyover shop-houses with props,
# import props + changed meshes, back up the level, place + save, render checks, then the packaged build.
#   bash tools/unreal/check/shops_ship.sh            (waits for TRELLIS, Unreal, Blender to be quiet)
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
PY=tools/.venv/bin/python
# all shop models used here exist; the kiosk retry may still be queued: hold TRELLIS through the yield watchdog
# (tools/props/yield_to_kiro.sh treats a fresh file in tools/unreal/check as "Kiro busy": kills the job, frees memory)
until grep -qE "sp-tea-stall-c: (ready|TRELLIS failed)" data/trellis-shops.log; do sleep 60; done   # the main pass is through
( while :; do touch tools/unreal/check/.hold_trellis; sleep 120; done ) & HOLD=$!
trap 'kill $HOLD 2>/dev/null; rm -f tools/unreal/check/.hold_trellis' EXIT
quiet() { ! pgrep -f "gen3d.sh|mlx-spatial-trellis2|tools/props/optimize.py|RunUAT|BuildCookRun|UnrealEditor|Blender.app/Contents/MacOS" >/dev/null; }
until quiet; do sleep 30; done; sleep 30; until quiet; do sleep 30; done
echo "[shops] $(date '+%H:%M') TRELLIS done: regenerate with all props"
$PY tools/hero/burns_road.py > build/check/gen_burns.log 2>&1 || { echo "[shops] burns_road gen FAILED"; exit 1; }
mkdir -p build/check/layout_bak; cp build/hero/flyovers_airport/layout.json build/check/layout_bak/airport_full.json
$PY tools/hero/flyovers.py clifton mazar airport > build/check/gen_fly.log 2>&1 || { echo "[shops] flyovers gen FAILED"; exit 1; }
$PY tools/hero/sea_fix.py flyovers_airport > /dev/null 2>&1
$PY - <<'EOF'
import json      # keep every building outline removed earlier (older sea-fix outlines too)
p = 'build/hero/flyovers_airport/layout.json'; L = json.load(open(p)); B = json.load(open('build/check/layout_bak/airport_full.json'))
k = lambda q: tuple(round(c, 1) for c in q[0]); have = {k(q) for q in L['originals']}
for q in B['originals']:
    if k(q) not in have: L['originals'].append(q); have.add(k(q))
json.dump(L, open(p, 'w')); print('[shops] airport originals', len(L['originals']))
EOF
grep -E "shop props" build/check/gen_burns.log build/check/gen_fly.log | sed 's/.*log://'
CAMS_BR=$($PY tools/hero/shop_cams.py burns_road | cut -d' ' -f2); CAMS_MZ=$($PY tools/hero/shop_cams.py flyovers_mazar | cut -d' ' -f2)
mkdir -p assets/staging/props_ue
for f in assets/raw/sp-*.baked.glb; do n=$(basename "$f" .baked.glb); cp "$f" "assets/staging/props_ue/$n.glb"; done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[shops] $(date '+%H:%M') import shop props"
JINNISTAN_PROPS=sp- bash tools/unreal/check/headless.sh /tmp/jinnistan_check/prop_import.py imp_shop_props > /dev/null
grep -q "\[props\] ALL DONE" build/check/imp_shop_props.log || { echo "[shops] PROP IMPORT FAILED (level not touched)"; exit 1; }
for job in burns_road:BR_Lot flyovers_clifton:FH_ flyovers_mazar:FH_ flyovers_airport:FH_; do
  st=${job%%:*}; only=${job#*:}
  echo "[shops] $(date '+%H:%M') import $st ($only)"
  JINNISTAN_STREET=$st JINNISTAN_ONLY=$only bash tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_$st > /dev/null
  grep -q "hero-import\] ALL DONE" build/check/imp_$st.log || { echo "[shops] IMPORT FAILED: $st - stopping (level not touched)"; exit 1; }
done
C="$HOME/UnrealBuild/Jinnistan/Content"; BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_before_shops"
mkdir -p "$BK"; echo "[shops] $(date '+%H:%M') backup -> $BK"
rsync -a --exclude '._*' "$C/Jinnistan/Maps" "$BK/" && rsync -a --exclude '._*' "$C/__ExternalActors__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalActors/" && rsync -a --exclude '._*' "$C/__ExternalObjects__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalObjects/" || { echo "[shops] BACKUP FAILED"; exit 1; }
echo "[shops] $(date '+%H:%M') place + save"
JINNISTAN_SAVE=1 bash tools/unreal/check/headless.sh /tmp/jinnistan_check/shop_commit.py shop_commit | grep shop-commit
grep -q "shop-commit\] SAVED" build/check/shop_commit.log || { echo "[shops] COMMIT FAILED - no build"; exit 1; }
[ "${NO_RENDER:-0}" = 1 ] && { echo "[shops] $(date '+%H:%M') placed (renders + build left to the caller)"; exit 0; }
echo "[shops] $(date '+%H:%M') renders"
JR_BEFORE=1 JINNISTAN_STREET=burns_road bash tools/unreal/check/render.sh district_render.py ue_shops_burns "$CAMS_BR" 200 > /dev/null
JR_BEFORE=1 JINNISTAN_STREET=flyovers_mazar bash tools/unreal/check/render.sh district_render.py ue_shops_mazar "$CAMS_MZ" 200 > /dev/null
pkill -f UnrealTraceServer; pkill -f CrashReportClient; sleep 5
[ "${NO_BUILD:-0}" = 1 ] && { echo "[shops] $(date '+%H:%M') done (no build)"; exit 0; }
echo "[shops] $(date '+%H:%M') game build"
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_shops.log 2>&1
grep -E "COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_shops.log
echo "[shops] $(date '+%H:%M') done"
