#!/bin/bash
# Run an Unreal Python script headless (no window; can import / save assets and the level).
#   tools/unreal/check/headless.sh <path/to/script.py> [log-name]
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; OUT="$REPO/build/check"; mkdir -p "$OUT"
LOG="$OUT/${2:-$(basename "$1" .py)}.log"
"/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd" "$HOME/UnrealBuild/Jinnistan/Jinnistan.uproject" -ExecutePythonScript="$1" -nullrhi \
  "-ini:Engine:[/Script/Engine.RendererSettings]:r.GenerateMeshDistanceFields=False" -unattended -nosplash -nop4 -NoLiveCoding -NoSound -abslog="$LOG" > "$OUT/out.log" 2>&1
echo "exit $?"; grep -E 'LogPython: |Error' "$LOG" | grep -v 'Display:' | cut -c34-240 | tail -30; pkill -f UnrealTraceServer || true
