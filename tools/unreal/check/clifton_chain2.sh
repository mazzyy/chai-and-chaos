#!/bin/bash
# Fix round: trees as single meshes, low Nanite residency, the new mall complex, the two Talwar monuments, then renders.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
H=tools/unreal/check/headless.sh
echo "[chain2] $(date '+%H:%M') trees"; $H /tmp/jinnistan_check/veg_import.py imp_veg2
echo "[chain2] $(date '+%H:%M') residency"; JINNISTAN_STREETS=dha_district JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/set_residency.py residency
for s in clifton_mall teen_talwar do_talwar; do
  echo "[chain2] $(date '+%H:%M') import $s"; JINNISTAN_STREET=$s JINNISTAN_RESIDENCY=0 $H /tmp/jinnistan_check/hero_import.py imp_$s
done
echo "[chain2] $(date '+%H:%M') render dha"; JINNISTAN_STREET=dha_district tools/unreal/check/render.sh district_render.py ue_dha street,gate,corner,drone 240
echo "[chain2] $(date '+%H:%M') render mall"; JINNISTAN_STREET=clifton_mall tools/unreal/check/render.sh district_render.py ue_mall2 approach,forecourt,drone 200
echo "[chain2] $(date '+%H:%M') render teen"; JINNISTAN_STREET=teen_talwar tools/unreal/check/render.sh district_render.py ue_teen front,side 150
echo "[chain2] $(date '+%H:%M') render do"; JINNISTAN_STREET=do_talwar tools/unreal/check/render.sh district_render.py ue_do front,side 150
echo "[chain2] $(date '+%H:%M') done"
