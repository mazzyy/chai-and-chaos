"""Import the chosen street sounds (assets/staging/sound, picked from /Volumes/CrucialSSD/voice_models/GameSounds) into
/Game/Jinnistan/Sound: S_Amb_* loop (crowd murmur, birds, sea wind), S_Bark* are one-shot voice calls. No level change.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/sound_import.py" sound_import"""
import os, sys
from pathlib import Path
import unreal
REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402
EAL = unreal.EditorAssetLibrary
R = "/Game/Jinnistan/Sound"
n = 0
for f in sorted((REPO / "assets" / "staging" / "sound").glob("S_*.wav")):
    iw.import_file(f, R, f.stem)
    s = EAL.load_asset(f"{R}/{f.stem}")
    if s:
        s.set_editor_property("looping", f.stem.startswith("S_Amb_"))
        EAL.save_loaded_asset(s); n += 1
unreal.log(f"[sound-import] ALL DONE {n} sounds")
