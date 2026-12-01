"""Speed up the existing L_KarachiOpenWorld without re-importing: draw distances and shadows per instance
group, sign draw distance, Nanite on prop meshes, the holed ground. Run inside Unreal (or headless with
-ExecutePythonScript). Safe to re-run. Works through the World Partition level in batches (load, tune,
save, unload) so memory stays low."""
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
os.environ.setdefault("JINNISTAN_UNREAL_EXPORT", str(HERE.parents[1] / "build" / "unreal"))
sys.path.insert(0, str(HERE))
import import_world as iw  # noqa: E402

EAL = unreal.EditorAssetLibrary
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log(f"[jinnistan-opt] {m}")


def find_mesh(name):
    for p in EAL.list_assets(f"{iw.GAME_ROOT}/Props", recursive=True):
        if p.split("/")[-1].split(".")[0] == name:
            a = EAL.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                return a
    return None


def tune_actor(a):
    label = a.get_actor_label()
    n = 0
    if label.startswith("Props_"):
        for comp in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            name = comp.get_name()
            key = next((k for k in sorted(iw.CULL_M, key=len, reverse=True) if name == k or name.startswith(k)), None)
            if key:
                iw.tune_instances(comp, key)
                n += 1
    elif label.startswith("SM_Signs"):
        sc = a.get_component_by_class(unreal.StaticMeshComponent)
        sc.set_editor_property("ld_max_draw_distance", iw.SIGN_DRAW_M * 100.0)
        sc.set_cast_shadow(False)
        n += 1
    return n


def actor_descs():
    try:
        r = WPL.get_actor_descs()
        return r[1] if isinstance(r, tuple) else r
    except Exception as e:
        unreal.log_warning(f"[jinnistan-opt] actor descs: {e}")
        return []


# 1) prop meshes: Nanite
n_nanite = 0
for p in EAL.list_assets(f"{iw.GAME_ROOT}/Props", recursive=True):
    m = EAL.load_asset(p)
    if isinstance(m, unreal.StaticMesh) and m.get_name() not in ("SM_Calibration", "SM_Ground", "SM_Tree", "SM_Palm"):
        if iw.enable_nanite(m):
            EAL.save_loaded_asset(m)
            n_nanite += 1
log(f"Nanite on {n_nanite} prop meshes")

# 2) instance groups + signs, batch by batch
descs = [d for d in actor_descs() if str(d.get_editor_property("label")).startswith(("Props_", "SM_Signs"))]
log(f"{len(descs)} prop / sign actors to tune")
tuned = 0
for i in range(0, len(descs), 40):
    batch = descs[i:i + 40]
    guids = [d.get_editor_property("guid") for d in batch]
    WPL.load_actors(guids)
    labels = {str(d.get_editor_property("label")) for d in batch}
    for a in eas.get_all_level_actors():
        if a.get_actor_label() in labels:
            tuned += tune_actor(a)
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    WPL.unload_actors(guids)
log(f"{tuned} instance groups / sign meshes tuned and saved")

# 3) ground with underpass openings
ground = find_mesh("SM_Ground") or iw.import_mesh(iw.EXPORT / "props" / "SM_Ground.glb", f"{iw.GAME_ROOT}/Props", "SM_Ground")
iw.complex_collision(ground)
EAL.save_loaded_asset(ground)
frame = iw.Frame(find_mesh("SM_Calibration"))
mat = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Ground")
n = 0
for a in eas.get_all_level_actors():
    if a.get_actor_label() == "Ground":
        comp = a.get_component_by_class(unreal.StaticMeshComponent)
        comp.set_static_mesh(ground)
        if mat:
            comp.set_material(0, mat)
        a.set_actor_scale3d(unreal.Vector(1, 1, 1))
        a.set_actor_location(frame.vec(0, 0, 0), False, False)
        n += 1
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log(f"ground: {n} actor(s) now SM_Ground (80 km, underpass openings); all saved")
