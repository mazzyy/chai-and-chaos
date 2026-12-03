#!/bin/bash
# 3 Dec: petrol plots also drop Kiro's 3D facade units (roofless shells), re-render, then the game build.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
while pgrep -f "fix_dec3.sh" >/dev/null; do sleep 15; done
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
C="$HOME/UnrealBuild/Jinnistan/Content"; BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_before_petrol_facades"
mkdir -p "$BK"; echo "[pf] $(date '+%H:%M') backup -> $BK"
rsync -a --exclude '._*' "$C/Jinnistan/Maps" "$BK/" && rsync -a --exclude '._*' "$C/__ExternalActors__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalActors/" && rsync -a --exclude '._*' "$C/__ExternalObjects__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalObjects/" || { echo "[pf] BACKUP FAILED"; exit 1; }
JINNISTAN_SAVE=1 bash tools/unreal/check/headless.sh /tmp/jinnistan_check/petrol_commit.py petrol_commit | grep -E "petrol-commit|district-place"
grep -q "petrol-commit\] SAVED" build/check/petrol_commit.log || { echo "[pf] PETROL COMMIT FAILED"; exit 1; }
echo "[pf] $(date '+%H:%M') renders"
PY=tools/.venv/bin/python
for g in saddar airport; do
  CAMS=$($PY -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/petrolcam_$g/layout.json'))['cams']))")
  JR_BEFORE=1 JINNISTAN_STREET=petrolcam_$g bash tools/unreal/check/render.sh district_render.py ue_petrol_$g "$CAMS" 200 | tail -1
done
pkill -f UnrealTraceServer; pkill -f CrashReportClient; sleep 5
echo "[pf] $(date '+%H:%M') game build"
bash tools/unreal/placement/cook_and_copy.sh > build/check/cook_dec3.log 2>&1
grep -E "COOK ENDED|SIGNATURE OK|COPIED TO DESKTOP" build/check/cook_dec3.log
echo "[pf] $(date '+%H:%M') done"
