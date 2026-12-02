#!/bin/bash
# Hero flyovers (Clifton group): import as NEW assets, place + render UNSAVED previews in the real level.
# Waits for any running cook / editor to finish first.   bash tools/unreal/check/flyover_chain.sh [group] [shots]
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
G=${1:-clifton}; SHOTS=${2:-Gizri_drive,Gizri_pier,Gizri_air,Icon_under,CliftonBridge_air,LillyBridge_drive}
while pgrep -f "RunUAT|BuildCookRun|UnrealEditor" >/dev/null; do sleep 30; done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py tools/unreal/check/*.py /tmp/jinnistan_check/ 2>/dev/null
echo "[fly] $(date '+%H:%M') import flyovers_$G"; JINNISTAN_STREET=flyovers_$G bash tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_fly_$G
echo "[fly] $(date '+%H:%M') render"; JINNISTAN_STREET=flyovers_$G bash tools/unreal/check/render.sh district_render.py ue_fly_$G "$SHOTS" 200
echo "[fly] $(date '+%H:%M') done"
