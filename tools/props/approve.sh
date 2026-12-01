#!/usr/bin/env bash
# Put approved props into the game (they come from TRELLIS into assets/staging/props first).
#   tools/props/approve.sh chai-stall charpai ...
set -euo pipefail
cd "$(cd "$(dirname "$0")/../.." && pwd)"
for id in "$@"; do
  cp "assets/staging/props/$id.glb" "assets/game/props/$id.glb"
  echo "approved $id -> assets/game/props/$id.glb"
done
