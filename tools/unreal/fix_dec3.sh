#!/bin/bash
# 3 Dec fix: the shop commit placed 0 props (looked for sp_x, the import made sp-x). Place them, re-render, diagnose petrol.
set -u
REPO="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$REPO"
mkdir -p /tmp/jinnistan_check; cp tools/unreal/*.py /tmp/jinnistan_check/
C="$HOME/UnrealBuild/Jinnistan/Content"; BK="/Volumes/CrucialSSD/Jinnistan Game/level-backups/$(date +%Y%m%d_%H%M)_before_shops_fix"
mkdir -p "$BK"; echo "[fix] $(date '+%H:%M') backup -> $BK"
rsync -a --exclude '._*' "$C/Jinnistan/Maps" "$BK/" && rsync -a --exclude '._*' "$C/__ExternalActors__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalActors/" && rsync -a --exclude '._*' "$C/__ExternalObjects__/Jinnistan/Maps/L_KarachiCity" "$BK/ExternalObjects/" || { echo "[fix] BACKUP FAILED"; exit 1; }
echo "[fix] $(date '+%H:%M') place shop props + save"
JINNISTAN_SAVE=1 bash tools/unreal/check/headless.sh /tmp/jinnistan_check/shop_commit.py shop_commit | grep -E "shop-commit\].*(placed|SAVED)"
grep -qE "shop-commit\] SAVED [1-9]" build/check/shop_commit.log || { echo "[fix] COMMIT PLACED NOTHING - stopping"; exit 1; }
echo "[fix] $(date '+%H:%M') petrol diag"
bash tools/unreal/check/headless.sh /tmp/jinnistan_check/petrol_diag.py petrol_diag > /dev/null; grep "petrol-diag" build/check/petrol_diag.log | sed 's/.*LogPython: //'
echo "[fix] $(date '+%H:%M') renders"
PY=tools/.venv/bin/python
CAMS_BR=$($PY -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/burns_road/layout.json'))['cams'] if c['name'].startswith('shop_')))")
CAMS_MZ=$($PY -c "import json;print(','.join(c['name'] for c in json.load(open('build/hero/flyovers_mazar/layout.json'))['cams'] if c['name'].startswith('shop_')))")
JR_BEFORE=1 JINNISTAN_STREET=burns_road bash tools/unreal/check/render.sh district_render.py ue_shops_burns "$CAMS_BR" 200 | tail -1
JR_BEFORE=1 JINNISTAN_STREET=flyovers_mazar bash tools/unreal/check/render.sh district_render.py ue_shops_mazar "$CAMS_MZ" 200 | tail -1
pkill -f UnrealTraceServer; pkill -f CrashReportClient
echo "[fix] $(date '+%H:%M') done"
