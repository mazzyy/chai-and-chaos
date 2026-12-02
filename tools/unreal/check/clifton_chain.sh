#!/bin/bash
# After Kiro closes Unreal: import the Clifton district + mall + trees as NEW assets (no level change), then render
# unsaved previews of both areas. Waits until Unreal has been closed 8 minutes (TRELLIS waits 10, so this goes first).
#   nohup tools/unreal/check/clifton_chain.sh > build/check/clifton_chain.log 2>&1 &
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
quiet=0
while (( quiet < 8 )); do
  if pgrep -f "UnrealEditor" >/dev/null; then quiet=0; else quiet=$((quiet + 1)); fi
  sleep 60
done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[chain] $(date '+%H:%M') import dha_district"; JINNISTAN_STREET=dha_district tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_dha
echo "[chain] $(date '+%H:%M') import clifton_mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_mall
echo "[chain] $(date '+%H:%M') import trees"; tools/unreal/check/headless.sh /tmp/jinnistan_check/veg_import.py imp_veg
echo "[chain] $(date '+%H:%M') render dha_district"; JINNISTAN_STREET=dha_district tools/unreal/check/render.sh district_render.py ue_dha street,gate,corner,drone 240
echo "[chain] $(date '+%H:%M') render clifton_mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall front,road,drone 240
echo "[chain] $(date '+%H:%M') done"
