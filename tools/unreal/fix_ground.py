"""Swap the level's Ground for SM_Ground: 80 km of land with openings over the underpass trenches.
Run inside Unreal on L_KarachiOpenWorld (Tools > Execute Python Script), or headless with -ExecutePythonScript."""
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
os.environ.setdefault("JINNISTAN_UNREAL_EXPORT", str(HERE.parents[1] / "build" / "unreal"))
sys.path.insert(0, str(HERE))
import import_world as iw  # noqa: E402

mesh = iw.import_mesh(iw.EXPORT / "props" / "SM_Ground.glb", f"{iw.GAME_ROOT}/Props", "SM_Ground")
iw.complex_collision(mesh)
EAL = unreal.EditorAssetLibrary
EAL.save_loaded_asset(mesh)
mat = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Ground")
frame = iw.Frame(EAL.load_asset(f"{iw.GAME_ROOT}/Props/SM_Calibration"))
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
n = 0
for a in eas.get_all_level_actors():
    if a.get_actor_label() == "Ground":
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        comp.set_static_mesh(mesh)
        if mat:
            comp.set_material(0, mat)
        a.set_actor_scale3d(unreal.Vector(1, 1, 1))
        a.set_actor_location(frame.vec(0, 0, 0), False, False)
        comp.set_collision_enabled(unreal.CollisionEnabled.QUERY_AND_PHYSICS)
        n += 1
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
unreal.log(f"[jinnistan-ground] {n} ground actor(s) now SM_Ground (80 km, underpass openings), saved")
