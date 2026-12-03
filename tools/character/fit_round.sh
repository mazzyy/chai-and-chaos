#!/bin/zsh
# One likeness-fitting round for the hero face (run after an Unreal probe/fit run has finished).
#   1. dump the head the last Unreal run exported (Blender)
#   2. compare it with the photos and warp it (fit_warp.py)
#   3. write the warped head as an FBX template (Blender)
#   4. archive this round and point the next Unreal run at the template
# Then run: tools/character/ue/run_editor.sh tools/character/ue/mh_probe.py
# Usage: fit_round.sh <round-number> [gain]
# NOCOPY=1 re-fits an archived round from its own files (after changing fit_warp.py) without copying out/
set -e
ROUND=$1; GAIN=${2:-1.0}
REPO="/Users/soomro/Desktop/Projects/GTA Pakistan"
RUN=/Volumes/CrucialSSD/ue_scratch/jc/out
ARCH=/Volumes/CrucialSSD/ue_scratch/jc/rounds/r$ROUND
BL=/Applications/Blender.app/Contents/MacOS/Blender
PY="$REPO/tools/.venv/bin/python"
mkdir -p "$ARCH"
if [[ -z "$NOCOPY" ]]; then
  cp "$RUN"/status.json "$RUN"/track_*.json "$RUN"/render_*.rgba "$RUN"/landmarks_initial.json "$RUN"/face_default.fbx "$ARCH"/
  "$BL" -b -P "$REPO/tools/character/blender_fbx_io.py" -- dump "$ARCH/face_default.fbx" "$ARCH/face.npz" 2>&1 | grep "\[fbx_io\]"
fi
"$PY" "$REPO/tools/character/fit_warp.py" --run "$ARCH" --mesh "$ARCH/face.npz" --landmarks "$ARCH/landmarks_initial.json" \
  --profile "$REPO/build/character/profile.json" --photo "$REPO/assets/ref/hero_character/hero-face-C.png" --gain "$GAIN" --out "$ARCH"
"$BL" -b -P "$REPO/tools/character/blender_fbx_io.py" -- write "$ARCH/face_default.fbx" "$ARCH/face_target.npy" "$ARCH/HeroTemplate_r$ROUND.fbx" 2>&1 | grep "\[fbx_io\]"
echo "$ARCH/HeroTemplate_r$ROUND.fbx" > /Volumes/CrucialSSD/ue_scratch/jc/template.txt
echo "round $ROUND ready: next Unreal run conforms to $ARCH/HeroTemplate_r$ROUND.fbx"
