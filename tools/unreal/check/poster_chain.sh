#!/bin/bash
# the owner's posters (poster3 sheet, 12 ads + 2 party posters): re-import billboards in both areas, then render (unsaved)
cd "$(cd "$(dirname "$0")/../../.." && pwd)"
while pgrep -f UnrealEditor >/dev/null; do sleep 15; done     # let a running import finish first
cp tools/unreal/*.py /tmp/jinnistan_check/
H=tools/unreal/check/headless.sh
echo "[poster] $(date '+%H:%M') import dha"; JINNISTAN_STREET=dha_district JINNISTAN_ONLY=DH_Billboards,DH_Signals JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_poster_dha
echo "[poster] $(date '+%H:%M') import mall"; JINNISTAN_STREET=clifton_mall JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_poster_mall
echo "[poster] $(date '+%H:%M') render mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall5 approach,road,forecourt 200
echo "[poster] $(date '+%H:%M') done"
