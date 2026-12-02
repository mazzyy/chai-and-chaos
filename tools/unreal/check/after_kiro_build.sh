#!/bin/bash
# Wait until Kiro has been idle for QUIET minutes (no Unreal / build processes, no changed files in the repo or the
# Unreal project), then make the latest game build unless one newer than every change already exists.
cd "$(cd "$(dirname "$0")/../../.." && pwd)"
QUIET=${QUIET:-15}
UP="$HOME/UnrealBuild/Jinnistan"; APP="$HOME/Desktop/JinnistanGame/Mac/Jinnistan.app/Contents/MacOS/Jinnistan"
busy() {
  pgrep -f "UnrealEditor|RunUAT|UnrealBuildTool|BuildCookRun" >/dev/null && return 0
  [ -n "$(find tools build/check build/map world "$UP/Content" "$UP/Source" "$UP/Config" -type f -mmin -$QUIET \
      -not -path '*/__pycache__/*' -not -path 'tools/mapplan/*' -not -path 'build/mapplan/*' -not -name 'after_kiro*' 2>/dev/null | head -1)" ] && return 0
  return 1
}
echo "[wait] $(date '+%H:%M') waiting for Kiro to be quiet for $QUIET min"
while busy; do sleep 60; done
echo "[wait] $(date '+%H:%M') Kiro is quiet"
newest=$(find "$UP/Content" "$UP/Source" "$UP/Config" -type f -newer "$APP" 2>/dev/null | head -1)
if [ -z "$newest" ]; then echo "[build] game build is already newer than every change: skipping"; exit 0; fi
echo "[build] $(date '+%H:%M') out of date (e.g. $newest): making the latest build"
pkill -f UnrealTraceServer; pkill -f CrashReportClient
bash tools/unreal/placement/cook_and_copy.sh
echo "[build] $(date '+%H:%M') finished"
