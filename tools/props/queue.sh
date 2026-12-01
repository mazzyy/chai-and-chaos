#!/usr/bin/env bash
# Turn every reference cut-out into a game prop, one at a time (TRELLIS needs most of the Air's memory).
#   nohup tools/props/queue.sh > data/trellis-queue.log 2>&1 &
# Writes to assets/staging/props + a preview in assets/ref/previews; skips props already made. Progress: data/trellis-queue.log
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

# id  triangles  texture_px  [seed]   (order = what the game needs most; change the seed if TRELLIS fails)
QUEUE=(
  "chai-stall 3000 512"
  "charpai 2000 256"
  "dish-antenna 1500 256"
  "food-cart 4000 512"
  "pmt-transformer 2500 256"
  "street-light 1500 256"
  "tomb-panel 3000 512"
  "plastic-chair 1200 256 7"
  "plastic-table 1200 256"
  "ac-unit 3500 1024"
  "balcony 4000 1024"
  "door 2500 1024"
  "gate 4000 1024"
  "door-wood 2500 1024"
  "door-carved 3500 1024"
  "door-steel 2000 1024"
  # "rickshaw 4000 512"   # vehicles are off for now
)

for entry in "${QUEUE[@]}"; do
  read -r id tris tex seed <<<"$entry"
  out="assets/staging/props/$id.glb"   # staging: goes into the game only after approval (tools/props/approve.sh)
  if [[ -f "$out" || -f "assets/game/props/$id.glb" ]]; then echo "[queue] $id: already done"; continue; fi
  img="assets/ref/props/$id.png"
  if [[ ! -f "$img" ]]; then echo "[queue] $id: no reference image, skipping"; continue; fi
  echo "[queue] $(date '+%H:%M') $id: TRELLIS start"
  if tools/props/gen3d.sh "$img" "$id" fast 30000 "${seed:-42}"; then
    tools/.venv/bin/python tools/props/optimize.py "assets/raw/$id.glb" "$out" --tris "$tris" --tex "$tex" \
      && echo "[queue] $(date '+%H:%M') $id: ready -> $out"
  else
    echo "[queue] $(date '+%H:%M') $id: TRELLIS failed"
  fi
done
echo "[queue] $(date '+%H:%M') all done"
