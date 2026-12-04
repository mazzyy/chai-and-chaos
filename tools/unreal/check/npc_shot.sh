#!/bin/bash
# Launch the packaged game at a place, wait, take screenshots of the screen, collect crowd + frame-rate lines.
#   tools/unreal/check/npc_shot.sh <name> <yaw> [place]
set -u
OUT="/Users/soomro/Desktop/Projects/GTA Pakistan/build/check/$1"; mkdir -p "$OUT"
pkill -f UnrealTraceServer; pkill -f CrashReportClient
~/Desktop/JinnistanGame/Mac/Jinnistan.app/Contents/MacOS/Jinnistan -windowed -ResX=1280 -ResY=720 -JinnPerf ${3:-"-JinnPlace=Burns Road"} -JinnYaw=$2 -JinnShot=22 > "$OUT/game.log" 2>&1 & P=$!
sleep 75
grep -E "jinn-crowd|jinn-perf|character .* missing" "$OUT/game.log" | cut -c1-140 | tail -8
kill $P; sleep 5
find ~/Library ~/Desktop/JinnistanGame -name "jinnshot_*.png" -mmin -3 2>/dev/null | while read f; do cp "$f" "$OUT/"; done; ls "$OUT"
