"""Place the Bagh garden + the Mazar on top of it + a tree avenue, all seated on the real ground.
The garden's solid foundation becomes the ground under the Mazar, so nothing floats."""
import os, sys, math, json
from pathlib import Path
import unreal
REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"] = "1"; os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw
iw.FORCE_REIMPORT = True
EAL = iw.EAL; GAME = iw.GAME_ROOT
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
def log(m): unreal.log(f"[jinnistan-garden] {m}")
SC = Path("/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad")

les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
cal = iw.import_mesh(iw.EXPORT / "props" / "SM_Calibration.glb", f"{GAME}/Props", "SM_Calibration")
frame = iw.Frame(cal)
world = json.loads((iw.EXPORT / "world.json").read_text())
sp = next((s for s in world["setpieces"] if s["id"] == "mazar-e-quaid"), None)
east, south = (sp["east"], sp["south"]) if sp else (-1000.61, -4601.6)
world_ctx = ues.get_editor_world()

# remove old Mazar + garden
killed = 0
for a in eas.get_all_level_actors():
    try:
        lbl = a.get_actor_label()
        if lbl in ("Hero_mazar", "Hero_garden") or lbl.startswith("Hero_tree") or "mazar-e-quaid" in lbl.lower():
            eas.destroy_actor(a); killed += 1
    except Exception: pass
log(f"removed {killed} old actor(s)")

# real ground Z under the Mazar (so the whole complex sits on the ground). A genuine ground hit near the
# Mazar is within ~50 m of z=0; anything else (a far miss, or a tall building) falls back to 0 and the
# garden's deep foundation fills the gap.
GZ = 0.0
try:
    hit = unreal.SystemLibrary.line_trace_single(
        world_ctx, frame.vec(east, south, 600.0), frame.vec(east, south, -400.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    if hit:
        z = hit.get_editor_property('impact_point').z
        if -5000.0 < z < 5000.0:
            GZ = z; log(f"ground hit z={z:.0f} -> GZ={GZ:.0f}")
        else:
            log(f"ground hit out of range z={z:.0f} -> GZ=0")
    else:
        log("ground raycast MISS -> GZ=0")
except Exception as ex:
    log(f"ground raycast error: {ex} -> GZ=0")

xy = frame.vec(east, south, 0.0)   # world XY of the Mazar centre

def place(glb, name, aid, z, yaw=0.0):
    m = iw.import_mesh(glb, f"{GAME}/World/SetPieces", aid)
    if not m: log(f"FAILED import {aid}"); return None
    iw.complex_collision(m)
    a = eas.spawn_actor_from_object(m, unreal.Vector(xy.x, xy.y, z))
    if yaw: a.set_actor_rotation(unreal.Rotator(0.0, 0.0, frame.yaw(yaw)), False)
    a.set_actor_label(name); a.set_folder_path("Jinnistan/SetPieces")
    try: iw.always_loaded(a)
    except Exception: pass
    return a, m

garden, gmesh = place(SC / "garden.glb", "Hero_garden", "SM_BaghGarden", GZ)
log(f"garden placed, top z={GZ:.0f}")
# give the pool surfaces the game's reflective/animated water material
try:
    mwater = EAL.load_asset("/Game/Jinnistan/Materials/M_Water")
    comp = garden.get_component_by_class(unreal.StaticMeshComponent)
    sm = comp.get_editor_property("static_mesh")
    for i, stm in enumerate(sm.get_editor_property("static_materials")):
        if "water" in str(stm.get_editor_property("material_slot_name")).lower():
            comp.set_material(i, mwater); log(f"M_Water applied to garden slot {i}")
except Exception as ex:
    log(f"water material override skipped: {ex}")
place(SC / "mazar-complete.glb", "Hero_mazar", "SM_MazarComplete", GZ, yaw=0.14)
log("mazar placed on garden")

# tree avenue along the marble paths (SM_Tree from the prop set)
tree = iw.import_mesh(iw.EXPORT / "props" / "SM_Tree.glb", f"{GAME}/Props", "SM_TreeAvenue")
if tree:
    locs = []
    for ly in (-120, -92, -64, 64, 92, 120):
        for lx in (-16, 16): locs.append((lx, ly))
    for lx in (-120, -92, -64, 64, 92, 120):
        for ly in (-16, 16): locs.append((lx, ly))
    for i, (lx, ly) in enumerate(locs):
        w = frame.vec(east + lx, south + ly, 0.0)
        a = eas.spawn_actor_from_object(tree, unreal.Vector(w.x, w.y, GZ - 20.0))
        a.set_actor_label(f"Hero_tree{i}"); a.set_folder_path("Jinnistan/SetPieces")
        s = 1.3 + (i % 3) * 0.15; a.set_actor_scale3d(unreal.Vector(s, s, s))
        a.set_actor_rotation(unreal.Rotator(0.0, 0.0, (i * 47) % 360), False)
        try: iw.always_loaded(a)
        except Exception: pass
    log(f"placed {len(locs)} avenue trees")

les.save_current_level()
EAL.save_directory(f"{GAME}/World/SetPieces", only_if_is_dirty=True, recursive=True)
log("level saved")
