set -uo pipefail
UE="/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor-Cmd"
UPROJ="/Users/soomro/UnrealBuild/Jinnistan/Jinnistan.uproject"
SC="/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad"
echo "=== PLACE garden + mazar + trees ==="
"$UE" "$UPROJ" -ExecutePythonScript="$SC/place_garden_mazar.py" -unattended -nosplash -nop4 -NoLiveCoding > "$SC/placegarden.log" 2>&1
grep -E "jinnistan-garden|FAILED|no static mesh|Error:" "/Users/soomro/Library/Logs/Unreal Engine/JinnistanEditor/Jinnistan.log" | tail -12
echo "=== COOK ==="
bash "$SC/cook_and_copy.sh"
