#!/usr/bin/env bash
set -uo pipefail
UAT="/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Build/BatchFiles/RunUAT.sh"
UPROJ="/Users/soomro/UnrealBuild/Jinnistan/Jinnistan.uproject"
ARCH="/Volumes/CrucialSSD/Jinnistan Game/build-out"
DEST="/Users/soomro/Desktop/JinnistanGame"
echo "=== COOK START $(date '+%H:%M:%S') ==="
# -build is REQUIRED: without it BuildCookRun reuses the existing game binary and only re-cooks content,
# so none of the C++ (minimap, fast travel, weather, 3D map) ever reached the shipped executable.
"$UAT" BuildCookRun -project="$UPROJ" -platform=Mac -clientconfig=Development \
  -build -cook -stage -pak -iostore -package -archive -archivedirectory="$ARCH" -stagingdirectory="/Volumes/CrucialSSD/Jinnistan Game/staging" \
  -nop4 -utf8output -unattended
rc=$?
echo "=== COOK ENDED rc=$rc $(date '+%H:%M:%S') ==="
if [ "$rc" -eq 0 ]; then
  APP="$ARCH/Mac/Jinnistan.app"
  if [ -d "$APP" ]; then
    mkdir -p "$DEST/Mac"
    rsync -a --inplace --delete --exclude '._*' --delete-excluded "$APP/" "$DEST/Mac/Jinnistan.app/"
    # the SSD (exFAT) adds ._ files that end up in the seal: re-sign the clean copy
    codesign --force --sign - --preserve-metadata=entitlements "$DEST/Mac/Jinnistan.app" && codesign --verify "$DEST/Mac/Jinnistan.app" && echo "SIGNATURE OK"
    echo "COPIED TO DESKTOP OK -> $DEST/Mac/Jinnistan.app"
  else
    echo "APP NOT FOUND at $APP"; ls -la "$ARCH/Mac" 2>/dev/null
  fi
fi
echo "--- disk ---"; df -h / | tail -1
