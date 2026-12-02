#!/usr/bin/env bash
# Clifton / DHA small props through local TRELLIS, one at a time (see docs/clifton-prop-prompts.md).
#   nohup tools/props/queue_clifton.sh > data/trellis-clifton.log 2>&1 &
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
QUEUE=("cl-generator 3000 512" "cl-planter 3000 512" "cl-dustbin 1500 256" "cl-barrier 1500 256" "cl-gas-riser 1500 256"
       "cl-water-cooler 2000 512" "cl-street-sign 800 256" "cl-bench 1500 512" "cl-ac-split 2500 512" "cl-kiosk 3000 512 7" "cl-pavilion 20000 2048 7" "cl-water-tank 1500 512")
# TRELLIS needs most of the Mac's memory: before each model, wait until Unreal has been closed for 10 minutes in a row
wait_for_unreal() {
  local quiet=0
  while (( quiet < 2 )); do
    if pgrep -f "UnrealEditor" >/dev/null; then
      (( quiet > 0 )) && echo "[queue] $(date '+%H:%M') Unreal opened again, waiting"
      quiet=0
    else
      quiet=$((quiet + 1))
    fi
    sleep 60
  done
}
for entry in "${QUEUE[@]}"; do
  read -r id tris tex seed <<<"$entry"
  out="assets/staging/props/$id.glb"
  [[ -f "$out" ]] && { echo "[queue] $id: already done"; continue; }
  src="assets/ref/props/$id.png"; [[ -f "$src" ]] || { echo "[queue] $id: no reference image yet"; continue; }
  img="assets/ref/props/${id}_cut.png"                       # Apple Vision cut-out (avoids TRELLIS's non-commercial RMBG)
  [[ -f "$img" ]] || tools/props/cutout "$src" "$img" || { echo "[queue] $id: cut-out failed"; continue; }
  wait_for_unreal
  echo "[queue] $(date '+%H:%M') $id: TRELLIS start"
  if tools/props/gen3d.sh "$img" "$id" fast 30000 "${seed:-42}"; then
    tools/.venv/bin/python tools/props/optimize.py "assets/raw/$id.glb" "$out" --tris "$tris" --tex "$tex" && echo "[queue] $(date '+%H:%M') $id: ready -> $out"
  else echo "[queue] $(date '+%H:%M') $id: TRELLIS failed"; fi
done
echo "[queue] $(date '+%H:%M') all done"
