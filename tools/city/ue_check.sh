#!/bin/bash
# Unreal check run for the city facades (saves nothing). Like tools/unreal/check/render.sh, but it always closes its
# own editor at the end (also after an error or a hang), so a failed check never leaves Unreal running.
#   tools/city/ue_check.sh <script.py in tools/unreal/check> <output-name> [max-minutes]
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; HERE="$REPO/tools/unreal/check"
OUT="$REPO/build/check"; RUN=/tmp/jinnistan_check; mkdir -p "$OUT" "$RUN"
cp "$HERE"/*.py "$RUN"/
export JR_OUT="$OUT/$2" JR_SHOTS="${JR_SHOTS:-}" JR_FIRST="${JR_FIRST:-180}"; LOG="$OUT/$2.log"; : > "$LOG"
MAX=$(( ${3:-25} * 12 ))
"/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$HOME/UnrealBuild/Jinnistan/Jinnistan.uproject" \
  "-ExecCmds=py $RUN/$1" -unattended -nosplash -nop4 -NoLiveCoding -NoSound -abslog="$LOG" > "$OUT/ue_stdout_$2.log" 2>&1 &
PID=$!
echo "editor pid $PID" > "$OUT/$2.status"
for i in $(seq 1 $MAX); do
  sleep 5
  kill -0 $PID 2>/dev/null || break
  grep -qE '\[jr\] (DONE|tick error)|LogPython: Error' "$LOG" 2>/dev/null && { sleep 20; break; }
  FREE=$(memory_pressure 2>/dev/null | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
  if [ -n "$FREE" ] && [ "$FREE" -lt 10 ]; then echo "memory guard: only $FREE% free, closing editor" >> "$OUT/$2.status"; break; fi
done
if kill -0 $PID 2>/dev/null; then kill $PID 2>/dev/null; sleep 10; kill -9 $PID 2>/dev/null; echo "closed editor $PID" >> "$OUT/$2.status"; fi
pkill -f UnrealTraceServer 2>/dev/null
echo "finished" >> "$OUT/$2.status"
