#!/bin/bash
# after the fix round: re-import Teen Talwar (rebuilt from the owner's reference sheet) and render it in Unreal
cd "/Users/soomro/Desktop/Projects/GTA Pakistan"
while kill -0 19966 2>/dev/null; do sleep 20; done
cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[teen] $(date '+%H:%M') import"; JINNISTAN_STREET=teen_talwar JINNISTAN_RESIDENCY=0 tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_teen2
echo "[teen] $(date '+%H:%M') render"; JINNISTAN_STREET=teen_talwar tools/unreal/check/render.sh district_render.py ue_teen2 front,quarter,far 150
echo "[teen] $(date '+%H:%M') done"
