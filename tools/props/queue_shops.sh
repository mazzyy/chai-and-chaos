#!/usr/bin/env bash
# Shop interior props (owner's images, docs/shop-prop-prompts.md) through local TRELLIS, one at a time.
# Waits until Unreal has been closed 2 minutes (TRELLIS needs most of the memory).
#   caffeinate -i tools/props/queue_shops.sh > data/trellis-shops.log 2>&1 &
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
QUEUE=("sp-grocery-shelf 9000 1024" "sp-cloth-shelf 9000 1024" "sp-pharmacy-counter 7000 1024" "sp-mobile-cabinet 7000 1024"
       "sp-mithai-counter-a 8000 1024" "sp-drinks-fridge 5000 1024" "sp-grocery-counter 7000 1024" "sp-kiosk 20000 2048 7"
       "sp-sacks 5000 1024" "sp-snack-strips 6000 1024" "sp-cloth-bolts 6000 1024" "sp-accessory-wall 6000 1024"
       "sp-tea-stall-a 8000 1024" "sp-cash-counter 4000 512" "sp-plastic-stools 3000 512" "sp-mithai-counter-b 8000 1024"
       "sp-tea-stall-b 8000 1024" "sp-tea-stall-c 8000 1024")
mkdir -p assets/staging/shops/3d
wait_for_unreal() {
  local quiet=0
  while (( quiet < 2 )); do
    if pgrep -f "UnrealEditor|RunUAT" >/dev/null; then quiet=0; else quiet=$((quiet + 1)); fi
    sleep 60
  done
}
build() {   # id tris tex seed -> 0 when the model is ready
  local id=$1 tris=$2 tex=$3 seed=$4
  local out="assets/staging/shops/3d/$id.glb"
  [[ -f "$out" ]] && { echo "[shops] $id: already done"; return 0; }
  local src="assets/staging/shops/$id.png"; [[ -f "$src" ]] || { echo "[shops] $id: no image"; return 0; }
  local img="assets/staging/shops/${id}_cut.png"           # Apple Vision cut-out (avoids TRELLIS's non-commercial RMBG)
  [[ -f "$img" ]] || tools/props/cutout "$src" "$img" || { echo "[shops] $id: cut-out failed"; return 0; }
  wait_for_unreal
  echo "[shops] $(date '+%H:%M') $id: TRELLIS start (seed $seed)"
  if tools/props/gen3d.sh "$img" "$id" fast 30000 "$seed"; then
    tools/.venv/bin/python tools/props/optimize.py "assets/raw/$id.glb" "$out" --tris "$tris" --tex "$tex" && { echo "[shops] $(date '+%H:%M') $id: ready -> $out"; return 0; }
  fi
  echo "[shops] $(date '+%H:%M') $id: TRELLIS failed (seed $seed)"; return 1
}
FAILED=()
for entry in "${QUEUE[@]}"; do
  read -r id tris tex seed <<<"$entry"
  build "$id" "$tris" "$tex" "${seed:-42}" || FAILED+=("$entry")
done
# a failed export (e.g. "chart_ids must be non-negative") is seed-dependent: retry with other seeds
for entry in "${FAILED[@]}"; do
  read -r id tris tex seed <<<"$entry"
  for s in 1234 777; do build "$id" "$tris" "$tex" "$s" && break; done
done
echo "[shops] $(date '+%H:%M') all done"
