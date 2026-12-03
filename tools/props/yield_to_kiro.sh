#!/usr/bin/env bash
# Pause the TRELLIS shop queue while Kiro works (Unreal open, or Kiro's files changed in the last QUIET minutes);
# resume it once Kiro has been quiet. The model in progress is STOPPED (killed, memory freed) and redone later:
# a SIGSTOP pause kept TRELLIS's ~10 GB resident and, with Kiro's Blender renders on top, hung the Mac (03:38 watchdog panic).
#   nohup tools/props/yield_to_kiro.sh > data/yield.log 2>&1 &
QUIET=${QUIET:-10}
UP="$HOME/UnrealBuild/Jinnistan"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
kiro_busy() {
  pgrep -f "UnrealEditor|RunUAT|BuildCookRun|Blender.app/Contents/MacOS" >/dev/null && return 0
  [ -n "$(find tools/map tools/city tools/unreal/check build/map world "$UP/Content" "$UP/Source" "$UP/Config" -type f -mmin -$QUIET \
          -not -path '*/__pycache__/*' -not -name '._*' 2>/dev/null | head -1)" ] && return 0
  return 1
}
trellis_pids() { pgrep -f "queue_shops.sh|gen3d.sh|mlx-spatial-trellis2|mlx_spatial|tools/props/optimize.py|tools/props/cutout"; }
state=run
while pgrep -f queue_shops.sh >/dev/null || [ $state = paused ]; do
  if kiro_busy; then
    if [ $state = run ]; then
      for p in $(pgrep -f "gen3d.sh|mlx-spatial-trellis2|mlx_spatial|tools/props/optimize.py"); do kill $p 2>/dev/null; done
      for p in $(pgrep -f queue_shops.sh); do kill -STOP $p 2>/dev/null; done      # the queue itself holds no memory
      state=paused; echo "[yield] $(date '+%H:%M') Kiro working: TRELLIS stopped (memory freed), queue on hold"; fi
  else
    if [ $state = paused ]; then
      pkill -f queue_shops.sh; sleep 2                                            # restart the queue: it skips finished models, redoes the stopped one
      nohup caffeinate -i tools/props/queue_shops.sh >> data/trellis-shops.log 2>&1 &
      state=run; echo "[yield] $(date '+%H:%M') Kiro quiet $QUIET min: TRELLIS queue restarted"; fi
  fi
  sleep 60
done
for p in $(trellis_pids); do kill -CONT $p 2>/dev/null; done
echo "[yield] $(date '+%H:%M') queue finished"
