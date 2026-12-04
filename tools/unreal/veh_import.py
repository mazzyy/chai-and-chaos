"""Import the owner's vehicles (tools/hero/vehicles_owner.py -> build/npc/vehicles/VO_*.glb) as NEW static meshes in
/Game/Jinnistan/Vehicles/<id> (Nanite, simple box collision); touches no level. AJinnistanCrowd parks them.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/veh_import.py" veh_import"""
import os
import sys
from pathlib import Path
import unreal
REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402
iw.FORCE_REIMPORT = True
EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
R = "/Game/Jinnistan/Vehicles"
done, bad = [], []
for f in sorted((REPO / "build" / "npc" / "vehicles").glob("VO_*.glb")):
    if f.stem == "VO_Police":
        continue
    dest = f"{R}/{f.stem}"
    if EAL.does_directory_exist(dest):
        EAL.delete_directory(dest)
    m = iw.import_mesh(f, dest, f.stem)
    if not m:
        bad.append(f.stem); continue
    try:
        sub.remove_collisions(m)
        sub.add_simple_collisions(m, unreal.ScriptingCollisionShapeType.BOX)
    except Exception as e:
        bad.append(f"{f.stem} collision {e}")
    ns = m.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", True)
    sub.set_nanite_settings(m, ns, apply_changes=True)
    for i, s in enumerate(m.get_editor_property("static_materials")):       # packaged game needs the usage flags
        mi = s.get_editor_property("material_interface")
        base = mi.get_base_material() if mi else None
        if base and not base.get_editor_property("used_with_nanite"):
            base.set_editor_property("used_with_nanite", True)
            unreal.MaterialEditingLibrary.recompile_material(base); EAL.save_loaded_asset(base)
    EAL.save_loaded_asset(m)
    done.append(f"{f.stem}:{m.get_path_name().split('.')[0]}")
EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
unreal.log(f"[veh-import] ALL DONE {len(done)} vehicles {done} problems {bad}")
