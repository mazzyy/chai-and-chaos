"""Replace the weak Mazar-e-Quaid setpiece in L_KarachiCity with the new marble model.
Leaves the two hero buildings (Hero_*) untouched."""
import os, sys, math, json
from pathlib import Path
import unreal
REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"]="1"; os.environ["JINNISTAN_UNREAL_EXPORT"]=str(REPO/"build"/"unreal")
sys.path.insert(0, str(REPO/"tools"/"unreal"))
import import_world as iw
iw.FORCE_REIMPORT=True
EAL=iw.EAL; GAME=iw.GAME_ROOT
eas=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
les=unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
def log(m): unreal.log(f"[jinnistan-mazar] {m}")

les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
cal=iw.import_mesh(iw.EXPORT/"props"/"SM_Calibration.glb", f"{GAME}/Props","SM_Calibration")
frame=iw.Frame(cal)
world=json.loads((iw.EXPORT/"world.json").read_text())
sp=next((s for s in world["setpieces"] if s["id"]=="mazar-e-quaid"), None)
east,south = (sp["east"],sp["south"]) if sp else (-2008.61,-3158.6)

# remove old Mazar actor(s) and any prior new one
killed=0
for a in eas.get_all_level_actors():
    try:
        lbl=a.get_actor_label()
        if "mazar-e-quaid" in lbl.lower() or lbl=="Hero_mazar":
            eas.destroy_actor(a); killed+=1
    except Exception: pass
log(f"removed {killed} old mazar actor(s)")

m=iw.import_mesh(Path("/Users/soomro/Downloads/3d assets_2/mazar-complete.glb"), f"{GAME}/World/SetPieces","SM_MazarComplete")
iw.complex_collision(m)
# find the real ground height under the Mazar so it sits ON the ground (not floating / not buried)
world_ctx = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
groundz = frame.vec(east, south, -0.3).z
try:
    hit = unreal.SystemLibrary.line_trace_single(
        world_ctx, frame.vec(east, south, 500.0), frame.vec(east, south, -300.0),
        unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
    if hit and hit.blocking_hit:
        groundz = hit.impact_point.z
        log(f"ground raycast hit z={groundz:.0f}")
    else:
        log("ground raycast MISS; using up=-0.3 fallback")
except Exception as ex:
    log(f"ground raycast error: {ex}; using fallback")
loc = frame.vec(east, south, 0.0); loc.z = groundz - 30.0   # base 0.3 m into the ground, no gap
a=eas.spawn_actor_from_object(m, loc)
a.set_actor_rotation(unreal.Rotator(roll=0.0,pitch=0.0,yaw=frame.yaw(0.14)), False)
a.set_actor_label("Hero_mazar")
a.set_folder_path("Jinnistan/SetPieces")
try: iw.always_loaded(a)
except Exception as ex: log(f"always_loaded skipped: {ex}")
log(f"placed new Mazar at ({east:.0f},{south:.0f})")
les.save_current_level()
EAL.save_directory(f"{GAME}/World/SetPieces", only_if_is_dirty=True, recursive=True)
log("level saved")
