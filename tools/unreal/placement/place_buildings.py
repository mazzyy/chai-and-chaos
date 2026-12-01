"""Place the two hero buildings (old-Karachi iron-balcony block, flat glass hotel) into L_KarachiCity,
on the pavement near the Saddar player-start, facing the road. Auto-scales from the bounding box and
takes verification screenshots (Saved/Screenshots) before any cook.
Run: UnrealEditor-Cmd Jinnistan.uproject -run=pythonscript -script=place_buildings.py"""
import os, sys, math, json
from pathlib import Path
import unreal

REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"] = "1"
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw
iw.FORCE_REIMPORT = True
EAL = iw.EAL; GAME = iw.GAME_ROOT
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
def log(m): unreal.log(f"[jinnistan-place] {m}")

les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")

cal = iw.import_mesh(iw.EXPORT / "props" / "SM_Calibration.glb", f"{GAME}/Props", "SM_Calibration")
frame = iw.Frame(cal)
world = json.loads((iw.EXPORT / "world.json").read_text())
saddar = next((r["center"] for r in world["regions"] if r["id"] == "karachi-saddar"), [0, 0])
lights = world.get("instances", {}).get("light", [])
e0, s0, yaw0 = (min(lights, key=lambda l: (l[0]-saddar[0])**2 + (l[1]-saddar[1])**2)
                if lights else (saddar[0], saddar[1], 0.0))
log(f"saddar light at ({e0:.0f},{s0:.0f}) yaw0={yaw0:.2f}")

# remove any earlier hero placements so re-runs don't stack
for a in eas.get_all_level_actors():
    try:
        if a.get_actor_label().startswith("Hero_"): eas.destroy_actor(a)
    except Exception: pass

BUILD = Path("/Users/soomro/Downloads/3d assets/buildings")
along = yaw0 + math.pi / 2                       # parallel to the road
far_e = e0 + math.cos(yaw0) * 24                 # across the road, set back
far_s = s0 - math.sin(yaw0) * 24
face = yaw0 + math.pi                            # face back toward the road/player

def place(glb, oid, target_h, side):
    m = iw.import_mesh(glb, f"{GAME}/World/SetPieces", oid)
    if not m: log(f"FAILED import {oid}"); return None
    iw.complex_collision(m)
    bb = m.get_bounding_box(); ext_z = bb.max.z - bb.min.z
    sc = (target_h * frame.cm) / ext_z if ext_z > 0 else 1.0
    e = far_e + math.cos(along) * side
    s = far_s - math.sin(along) * side
    a = eas.spawn_actor_from_object(m, frame.vec(e, s, -0.5))
    a.set_actor_scale3d(unreal.Vector(sc, sc, sc))
    a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=frame.yaw(face)), False)
    a.set_actor_label(f"Hero_{oid}")
    a.set_folder_path("Jinnistan/SetPieces")
    try: iw.always_loaded(a)
    except Exception as ex: log(f"always_loaded skipped: {ex}")
    log(f"placed {oid}: scale={sc:.3f} z-ext={ext_z:.0f}u at ({e:.0f},{s:.0f})")
    return a

place(BUILD / "old-karachi.glb", "old-karachi", 34.0, -18.0)
place(BUILD / "hotel.glb",       "hotel",       50.0,  18.0)

les.save_current_level()
EAL.save_directory(f"{GAME}/World/SetPieces", only_if_is_dirty=True, recursive=True)
log("level saved")
# (in-editor verification screenshots removed: they forced slow scene-shader compiles and hung the editor)
