#!/bin/zsh
# Run a Python script inside the JinnCharacter (MetaHuman workshop) editor on the SSD.
# Usage: run_editor.sh <script.py>   (script is copied to a space-free path first)
# env JC_PROJECT=<.uproject> runs it in another project instead (e.g. the game, ~/UnrealBuild/Jinnistan)
# env JC_MAP=/Game/... opens that map instead of the project's startup map
set -e
ENGINE="/Volumes/CrucialSSD/Unreal Engine/UE_5.8/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor"
PROJ="${JC_PROJECT:-/Volumes/CrucialSSD/Unreal Projects/JinnCharacter/JinnCharacter.uproject}"
mkdir -p /Volumes/CrucialSSD/ue_scratch/jc /Volumes/CrucialSSD/DDC/Local
cp "$1" /Volumes/CrucialSSD/ue_scratch/jc/
S="/Volumes/CrucialSSD/ue_scratch/jc/$(basename "$1")"
LOG="/Volumes/CrucialSSD/ue_scratch/jc/out/$(basename "$1" .py).log"
# keep the derived-data cache (shaders etc.) on the SSD: the internal disk is nearly full
exec env "UE-LocalDataCachePath=/Volumes/CrucialSSD/DDC/Local" "$ENGINE" "$PROJ" ${JC_MAP:+"$JC_MAP"} "-ExecCmds=py $S" -nosplash -nop4 -NoLiveCoding -NoSound -abslog="$LOG"
