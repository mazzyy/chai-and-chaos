#!/bin/bash
# Blender preview render with a memory guard (the 3 Dec 03:38 reboot: Blender + TRELLIS + Unreal ran the Mac out of memory).
# Waits until at least START % memory is free, then renders; kills Blender at once if free memory drops below STOP %.
#   tools/city/blender_guard.sh <build dir> <out prefix> [camera names...]
set -u
START=${START:-35}; STOP=${STOP:-15}
free_pct() { memory_pressure 2>/dev/null | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}'; }
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
for i in $(seq 1 120); do
  f=$(free_pct); [ -n "$f" ] && [ "$f" -ge "$START" ] && break
  echo "[guard] waiting: only $f% free"; sleep 15
done
"/Applications/Blender.app/Contents/MacOS/Blender" -b -P "$REPO/tools/hero/preview.py" -- "$@" > "${1%/}/blender.log" 2>&1 &
PID=$!
while kill -0 $PID 2>/dev/null; do
  f=$(free_pct)
  if [ -n "$f" ] && [ "$f" -lt "$STOP" ]; then
    echo "[guard] only $f% free: Blender stopped"; kill -9 $PID; exit 2
  fi
  sleep 3
done
wait $PID; echo "[guard] done rc=$?"
