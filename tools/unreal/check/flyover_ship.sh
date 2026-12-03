#!/bin/bash
# Back up the level, save the hero flyover groups into it, then make the packaged game build.
#   bash tools/unreal/check/flyover_ship.sh [groups]
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"; REPO="$(cd "$HERE/../../.." && pwd)"; cd "$REPO"
G=${1:-clifton,mazar,airport}
while pgrep -f "RunUAT|BuildCookRun|UnrealEditor" >/dev/null; do sleep 30; done
C="$HOME/UnrealBuild/Jinnistan/Content"; BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_before_flyovers"
mkdir -p "$BK"; echo "[ship] $(date '+%H:%M') backup -> $BK"
rsync -a --exclude '._*' "$C/Jinnistan/Maps" "$BK/" && rsync -a --exclude '._*' "$C/__ExternalActors__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalActors/" && rsync -a --exclude '._*' "$C/__ExternalObjects__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalObjects/" || { echo "[ship] BACKUP FAILED"; exit 1; }
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
for st in dha_district clifton_mall; do                      # Clifton district + Dolmen mall (owner asked to see them in game)
  echo "[ship] $(date '+%H:%M') import $st"
  JINNISTAN_STREET=$st JINNISTAN_RESIDENCY=0 bash tools/unreal/check/headless.sh /tmp/jinnistan_check/hero_import.py imp_$st > /dev/null
  grep -q "hero-import\] ALL DONE" build/check/imp_$st.log || { echo "[ship] IMPORT FAILED: $st - stopping before the save"; exit 1; }
done
echo "[ship] $(date '+%H:%M') save flyovers into the level: $G"
JINNISTAN_GROUPS=$G bash tools/unreal/check/headless.sh /tmp/jinnistan_check/flyover_commit.py fly_commit
grep -q "fly-commit\] SAVED" build/check/fly_commit.log || { echo "[ship] COMMIT FAILED - no build"; exit 1; }
echo "[ship] $(date '+%H:%M') game build"; pkill -f UnrealTraceServer; pkill -f CrashReportClient
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_flyovers.log 2>&1
grep -E "COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_flyovers.log
echo "[ship] $(date '+%H:%M') done"
