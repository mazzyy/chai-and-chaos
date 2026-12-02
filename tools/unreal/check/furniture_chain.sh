#!/bin/bash
# detailed billboards (pole, V, rooftop, gantry, wraps, LED, lamp banners) + traffic signals: import and render (unsaved)
cd "/Users/soomro/Desktop/Projects/GTA Pakistan"
while kill -0 27248 2>/dev/null; do sleep 20; done
cp tools/unreal/*.py /tmp/jinnistan_check/
H=tools/unreal/check/headless.sh
echo "[sf] $(date '+%H:%M') import dha"; JINNISTAN_STREET=dha_district JINNISTAN_ONLY=DH_Billboards,DH_Signals JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_sf_dha
echo "[sf] $(date '+%H:%M') import mall"; JINNISTAN_STREET=clifton_mall JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_sf_mall
echo "[sf] $(date '+%H:%M') render mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall4 approach,road,forecourt 200
echo "[sf] $(date '+%H:%M') done"
