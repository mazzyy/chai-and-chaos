set -uo pipefail
BL="/Applications/Blender.app/Contents/MacOS/Blender"
SC="/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad"
PLAT="/Users/soomro/Downloads/3d assets_2/sample_2026-11-30T190035.200.glb"
echo "=== COMBINE ==="
"$BL" -b -noaudio -P "$SC/bl_mazar_full.py" -- "$PLAT" "$SC/maus-proc.glb" "$SC/mazar-complete.glb" 30.0 0.42 2>&1 | grep -iE "MAZAR-FULL|error" | tail -2
bash "$SC/final_mazar.sh"
