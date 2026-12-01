"""In-place update of L_KarachiCity (no level rebuild, so weather, cars and hero buildings stay):
  1. rebuild M_Water (and its users) so it compiles again
  2. re-import every chunk / tile mesh (vertex-colour fix); tiles lose Nanite because translucent surf cannot use it
  3. replace the Mazar + garden actors with the new models; the garden uses M_Water, the map's own grass is the lawn
Run in the full editor:  UnrealEditor ~/UnrealBuild/Jinnistan/Jinnistan.uproject "-ExecCmds=py <path without spaces>"
or headless with -ExecutePythonScript. Env JINNISTAN_REPO overrides the repo path."""
import json
import math
import os
import sys
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
os.environ["JINNISTAN_FORCE"] = "1"
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

iw.FORCE_REIMPORT = True
EAL, GAME = iw.EAL, iw.GAME_ROOT
LAND = REPO / "assets" / "staging" / "landmarks"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


def log(m):
    unreal.log(f"[fix-world] {m}")


def set_nanite(mesh, on):
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    ns = mesh.get_editor_property("nanite_settings")
    if ns.get_editor_property("enabled") == on:
        return
    ns.set_editor_property("enabled", on)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)


les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
world = json.loads((iw.EXPORT / "world.json").read_text())

# 1) water
iw.FORCE_REIMPORT = False
water_n = iw.import_texture("water_n.jpg", normal=True)
iw.FORCE_REIMPORT = True
m_water = iw.water_material(water_n)
EAL.save_loaded_asset(m_water)
log("M_Water rebuilt")

# existing shared materials only (do not rebuild them here: look_upgrade's M_Surface would be lost)
M = f"{GAME}/Materials"
mats = {s: EAL.load_asset(f"{M}/Instances/MI_{s.capitalize()}") for s in
        ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
mats["roof"] = mats["trim"] = mats["concrete"]
mats["metal"] = mats["lamp"] = mats["prop"]
mats["facade"] = EAL.load_asset(f"{M}/M_Facade")
mats["water"] = m_water
mats["surf"] = EAL.load_asset(f"{M}/M_Surf")
missing = [k for k, v in mats.items() if not v]
if missing:
    raise RuntimeError(f"missing materials {missing}")

# 2) meshes
fails = []
for kind in () if os.environ.get("JINNISTAN_SKIP_MESHES") else ("chunks", "tiles"):
    folder = f"{GAME}/World/{kind.capitalize()}"
    items = [c for c in world[kind] if "file" in c]
    for i, c in enumerate(items):
        name = Path(c["file"]).stem
        mesh = iw.import_mesh(iw.EXPORT / c["file"], folder, name)
        want = f"{folder}/{name}/StaticMeshes/{name}"
        if not mesh or mesh.get_path_name().split(".")[0] != want:
            fails.append((name, mesh.get_path_name() if mesh else None))
            continue
        iw.assign_materials(mesh, mats)
        set_nanite(mesh, kind == "chunks")
        if (i + 1) % 40 == 0 or i + 1 == len(items):
            EAL.save_directory(folder, only_if_is_dirty=True, recursive=True)
            unreal.SystemLibrary.collect_garbage()
            log(f"{kind} {i + 1}/{len(items)}")
log(f"re-imported, {len(fails)} failures {fails[:5]}")

# 3) Mazar + garden. Re-import does NOT refresh existing textures: give a changed model a new file name.
iw.FORCE_REIMPORT = False
cal = EAL.load_asset(f"{GAME}/Props/SM_Calibration/StaticMeshes/SM_Calibration")
if not cal:
    cal = iw.import_mesh(iw.EXPORT / "props" / "SM_Calibration.glb", f"{GAME}/Props", "SM_Calibration")
frame = iw.Frame(cal)
iw.FORCE_REIMPORT = True
sp = next(s for s in world["setpieces"] if s["id"] == "mazar-e-quaid")
east, south = sp["east"], sp["south"]
new = {}
for glb in ("garden-paths", "mazar-quaid"):
    mesh = iw.import_mesh(LAND / f"{glb}.glb", f"{GAME}/World/SetPieces", glb)
    if not mesh:
        raise RuntimeError(f"{glb} not imported")
    iw.complex_collision(mesh)
    set_nanite(mesh, False)          # full detail at any distance and exact collision
    slots = [str(sm.get_editor_property("material_slot_name")) for sm in mesh.get_editor_property("static_materials")]
    for i, slot in enumerate(slots):
        if "water" in slot.lower():
            mesh.set_material(i, m_water)
    EAL.save_loaded_asset(mesh)
    log(f"{glb}: slots {slots}, tris {mesh.get_num_triangles(0)}")
    new[glb] = mesh
killed, trees = 0, []
for a in eas.get_all_level_actors():
    lbl = a.get_actor_label()
    if lbl in ("Hero_mazar", "Hero_garden") or "mazar-e-quaid" in lbl.lower():
        eas.destroy_actor(a)
        killed += 1
    elif lbl.startswith("Hero_tree"):
        trees.append(a)
log(f"removed {killed} old actors")
for glb, label, yaw in (("garden-paths", "Hero_garden", 0.14), ("mazar-quaid", "Hero_mazar", 0.14)):
    a = eas.spawn_actor_from_object(new[glb], frame.vec(east, south, 0.0))
    a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=frame.yaw(yaw)), False)
    a.set_actor_label(label)
    a.set_folder_path("Jinnistan/SetPieces")
    iw.always_loaded(a)
    log(f"{label} at {a.get_actor_location()} yaw {a.get_actor_rotation().yaw:.1f}")
# avenue trees: turn with the garden (they were unrotated, so the outer ones stood on the paths), clear of the fountain plaza
spots = [(sx * (24 if abs(d) == 92 else 16), d) for d in (-120, -92, -64, 64, 92, 120) for sx in (-1, 1)]
spots += [(d, sy * 16) for d in (-120, -92, -64, 64, 92, 120) for sy in (-1, 1)]
co, si = math.cos(0.14), math.sin(0.14)
for a, (lx, ln) in zip(sorted(trees, key=lambda t: t.get_actor_label()), spots):
    e, n = lx * co - ln * si, lx * si + ln * co
    a.set_actor_location(frame.vec(east + e, south - n, -0.2), False, False)
log(f"{len(trees)} avenue trees realigned")
les.save_current_level()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
log("ALL DONE saved")
