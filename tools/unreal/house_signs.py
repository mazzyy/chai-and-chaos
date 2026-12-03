"""Follow-up to house_commit.py: shop sign boards that stood on replaced buildings. Imports the sign mesh copies
(build/city/houses/signs/<SM_Signs_x>_house.glb, M_Signs, same Nanite setting as the original) and swaps them into the
SM_Signs_x actors of L_KarachiCity, then saves (only if every copy was swapped).
  tools/unreal/check/headless.sh "$PWD/tools/unreal/house_signs.py" house_signs"""
import json
import os
import sys
from pathlib import Path
import unreal
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402
iw.FORCE_REIMPORT = True
EAL = iw.EAL
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
DEST = f"{iw.GAME_ROOT}/City/Houses/Signs"


def log(m):
    unreal.log(f"[house-signs] {m}")


files = sorted((REPO / "build" / "city" / "houses" / "signs").glob("*_house.glb"))
m_signs = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Signs")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("SM_Signs_")])
actors = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("SM_Signs_")}
done = []
for f in files:
    name = f.stem[:-len("_house")]
    a = actors.get(name)
    if a is None:
        log(f"actor {name} not found")
        continue
    sc = a.get_component_by_class(unreal.StaticMeshComponent)
    old = sc.get_editor_property("static_mesh")
    if EAL.does_directory_exist(f"{DEST}/{f.stem}"):
        EAL.delete_directory(f"{DEST}/{f.stem}")
    mesh = iw.import_mesh(f, f"{DEST}/{f.stem}", f.stem)
    if not mesh:
        log(f"not imported {f.name}")
        continue
    for i in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(i, m_signs)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", bool(old.get_editor_property("nanite_settings").get_editor_property("enabled")) if old else False)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    EAL.save_loaded_asset(mesh)
    a.modify(); sc.modify()
    sc.set_editor_property("static_mesh", mesh)
    done.append(name)
if len(done) == len(files):
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"SAVED: {len(done)} sign meshes swapped ({done})")
else:
    log(f"ABORT, nothing saved: swapped {len(done)} of {len(files)}")
log("ALL DONE")
