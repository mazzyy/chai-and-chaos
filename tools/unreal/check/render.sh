#!/bin/bash
# Headless Unreal render check (does NOT save the level).
#   tools/unreal/check/render.sh <script.py> <output-name> [shots] [first-wait-seconds]
#   e.g. tools/unreal/check/render.sh hero_render.py burns street,front,top
# PNGs land in build/check/<output-name>/. The editor's -ExecCmds=py cannot take a path with spaces
# ("GTA Pakistan"), so the scripts are copied to /tmp/jinnistan_check first.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"
OUT="$REPO/build/check"; RUN=/tmp/jinnistan_check; mkdir -p "$OUT" "$RUN"
cp "$HERE"/*.py "$RUN"/
export JR_OUT="$OUT/$2" JR_SHOTS="${3:-}" JR_FIRST="${4:-150}"; LOG="$OUT/$2.log"; : > "$LOG"
"/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$HOME/UnrealBuild/Jinnistan/Jinnistan.uproject" \
  "-ExecCmds=py $RUN/$1" -unattended -nosplash -nop4 -NoLiveCoding -NoSound -abslog="$LOG" > "$OUT/ue_stdout.log" 2>&1 &
for i in $(seq 1 120); do sleep 5; grep -qE '\[jr\] (DONE|tick error)|LogPython: Error' "$LOG" 2>/dev/null && break; done
grep -E '\[jr\]|hero-place|LogPython: Error|Failed to compile Mat' "$LOG" | cut -c1-210 | tail -22
echo "images: $JR_OUT"
