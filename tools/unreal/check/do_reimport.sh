#!/bin/bash
# after the Teen Talwar re-import: re-import Do Talwar (rebuilt from the owner's reference sheet) and render it
cd "/Users/soomro/Desktop/Projects/GTA Pakistan"
while kill -0 21285 2>/dev/null; do sleep 20; done
cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[do] $(date '+%H:%M') import"; JINNISTAN_STREET=do_talwar JINNISTAN_RESIDENCY=0 tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_do2
echo "[do] $(date '+%H:%M') render"; JINNISTAN_STREET=do_talwar tools/unreal/check/render.sh district_render.py ue_do2 far,quarter 150
echo "[do] $(date '+%H:%M') done"
