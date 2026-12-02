#!/bin/bash
# Clifton props into Unreal (new assets), then unsaved renders of both areas with the props placed
cd "$(cd "$(dirname "$0")/../../.." && pwd)"
while pgrep -f UnrealEditor >/dev/null || pgrep -f gen3d.sh >/dev/null; do sleep 15; done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
echo "[props] $(date '+%H:%M') import"; tools/unreal/check/headless.sh /tmp/jinnistan_check/prop_import.py imp_props
echo "[props] $(date '+%H:%M') render dha"; JINNISTAN_STREET=dha_district tools/unreal/check/render.sh district_render.py ue_dha_props street,gate,corner 240
echo "[props] $(date +%H:%M) render mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall_props props_forecourt,forecourt 200
echo "[props] $(date '+%H:%M') done"
