set -uo pipefail
BL="/Applications/Blender.app/Contents/MacOS/Blender"
UE="/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd"
UPROJ="/Users/soomro/UnrealBuild/Jinnistan/Jinnistan.uproject"
SC="/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad"
PLAT="/Users/soomro/Downloads/3d assets_2/sample_2026-11-30T190035.200.glb"
MAUS="/Users/soomro/Downloads/3d assets_2/mazar-final.glb"
echo "=== 1 BLENDER REBUILD ==="
"$BL" -b -noaudio -P "$SC/bl_mazar_full.py" -- "$PLAT" "$MAUS" "$SC/mazar-complete.glb" 30.0 0.42 2>&1 | grep -E "MAZAR-FULL|Error|Traceback" | tail -3
cp "$SC/mazar-complete.glb" "/Users/soomro/Downloads/3d assets_2/mazar-complete.glb"
echo "copied $(wc -c < '/Users/soomro/Downloads/3d assets_2/mazar-complete.glb') bytes"
echo "=== 2 PLACE ==="
"$UE" "$UPROJ" -ExecutePythonScript="$SC/place_mazar.py" -unattended -nosplash -nop4 -NoLiveCoding > "$SC/placemazar3.log" 2>&1
echo "=== 3 CHECK ==="
rm -f "$SC"/mazar_test/*.png 2>/dev/null
"$UE" "$UPROJ" -ExecutePythonScript="$SC/mazar_check.py" -unattended -nosplash -nop4 -NoLiveCoding > "$SC/mazarcheck3.log" 2>&1
echo "=== DONE; PNGs: $(ls "$SC"/mazar_test/*.png 2>/dev/null | wc -l) ==="
