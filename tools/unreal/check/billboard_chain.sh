#!/bin/bash
# billboards + the game's street light in the Clifton areas: import the changed meshes, then render (unsaved)
cd "/Users/soomro/Desktop/Projects/GTA Pakistan"
while kill -0 21484 2>/dev/null; do sleep 20; done
cp tools/unreal/*.py /tmp/jinnistan_check/
H=tools/unreal/check/headless.sh
echo "[bb] $(date '+%H:%M') import dha (billboards, poles)"; JINNISTAN_STREET=dha_district JINNISTAN_ONLY=DH_Billboards,DH_Poles JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_bb_dha
echo "[bb] $(date '+%H:%M') import mall"; JINNISTAN_STREET=clifton_mall JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_bb_mall
echo "[bb] $(date '+%H:%M') render dha"; JINNISTAN_STREET=dha_district tools/unreal/check/render.sh district_render.py ue_dha3 street,drone 240
echo "[bb] $(date '+%H:%M') render mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall3 approach,road,forecourt 200
echo "[bb] $(date '+%H:%M') done"
