"""Import the Clifton street props (assets/staging/props/cl-*.glb) and the shop props (sp-*) as new static meshes under /Game/Jinnistan/Hero/props/<cl_name>.
Small props: no Nanite, simple box collision. Touches no level.   Run with tools/unreal/check/headless.sh."""
import os, sys
from pathlib import Path
import unreal
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402
EAL = iw.EAL
R = "/Game/Jinnistan/Hero/props"
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
ONLY = os.environ.get("JINNISTAN_PROPS", "cl-,sp-").split(",")      # sp-*: shop props (tools/hero/shop_props.py)
for f in sorted(p for p in (REPO / "assets/staging/props_ue").glob("*.glb") if any(p.stem.startswith(o) for o in ONLY)):   # re-saved without meshopt (tools/blender/decompress_glb.py)
    name = f.stem.replace("-", "_")
    if EAL.does_directory_exist(f"{R}/{name}"):
        EAL.delete_directory(f"{R}/{name}")
    sm = iw.import_mesh(f, R, name)
    if not sm:
        unreal.log_error(f"[props] failed {f}"); continue
    for m in sm.get_editor_property("static_materials"):
        mi = m.get_editor_property("material_interface")
        if mi and isinstance(mi, unreal.Material):
            mi.set_editor_property("used_with_nanite", True); EAL.save_loaded_asset(mi)
    try:
        sub.remove_collisions(sm); sub.add_simple_collisions(sm, unreal.ScriptingCollisionShapeType.BOX)
    except Exception as e:
        unreal.log_warning(f"[props] collision {e}")
    EAL.save_loaded_asset(sm)
    unreal.log(f"[props] {name} ok")
EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
unreal.log("[props] ALL DONE")
