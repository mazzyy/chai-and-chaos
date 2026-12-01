#!/usr/bin/env bash
# Image -> textured GLB with TRELLIS.2 (MLX 8-bit) on Apple Silicon.
#
# Usage:
#   tools/props/gen3d.sh <image> <asset_id> [fast|hq] [target_faces] [seed]
#
#   fast = 512 pipeline (~49 min on the M4 Air 16 GB with other apps open, ~6 GB GPU memory)
#   hq   = 1024_cascade (slower, best quality)
#
# Output: assets/raw/<asset_id>.glb (+ <asset_id>.diag.json)
# Tips: one object, 3/4 view, plain or transparent background (RGBA alpha is used
# directly; RGB images go through RMBG-2.0 background removal, which is
# non-commercial licensed - prefer RGBA inputs for assets you plan to ship).
# Close Blender / heavy browser tabs while it runs on a 16 GB machine.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
MLX="$ROOT/tools/mlx-spatial"
W="$MLX/weights/trellis2-mlx-8bit"

IMG="${1:?image path}"
ID="${2:?asset id}"
MODE="${3:-fast}"
FACES="${4:-}"
SEED="${5:-42}"

case "$MODE" in
  fast) PIPE=512 ;;
  hq)   PIPE=1024_cascade ;;
  *) echo "mode must be fast or hq" >&2; exit 1 ;;
esac

IMG_ABS="$(cd "$(dirname "$IMG")" && pwd)/$(basename "$IMG")"
# The generator writes decoded/*.npz (~130 MB) and manifests next to its output,
# so it runs in a work dir and only the GLB + diagnostics are copied to assets/raw.
WORK="$MLX/outputs/$ID"
OUT="$ROOT/assets/raw/$ID.glb"
mkdir -p "$ROOT/assets/raw" "$WORK"

ARGS=(generate-textured "$W" "$IMG_ABS"
  --dino-root "$W/dinov3" --rmbg-root "$W/rmbg"
  --output "$WORK/model.glb" --pipeline-type "$PIPE" --seed "$SEED"
  --glb-diagnostics-path "$WORK/diag.json")
[[ -n "$FACES" ]] && ARGS+=(--glb-target-faces "$FACES")

echo "[gen3d] $ID  <- $IMG  ($MODE / $PIPE, seed $SEED${FACES:+, faces $FACES})"
START=$(date +%s)
cd "$MLX"
uv run mlx-spatial-trellis2 "${ARGS[@]}"
cp "$WORK/model.glb" "$OUT"
cp "$WORK/diag.json" "$ROOT/assets/raw/$ID.diag.json"
echo "[gen3d] done in $(( $(date +%s) - START ))s -> $OUT"
