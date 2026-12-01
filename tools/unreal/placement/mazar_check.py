"""Capture the placed Mazar-e-Quaid in-engine. It's an always_loaded setpiece, so it renders in a headless
editor capture (the surrounding streamed ground may show default material, but the Mazar itself is real)."""
import os, sys, json, math
from pathlib import Path
import unreal

REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"] = "1"
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw

OUT = Path("/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad/mazar_test")
OUT.mkdir(parents=True, exist_ok=True)
def log(m): unreal.log(f"[mazar-check] {m}")

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
WCTX = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
cal = iw.import_mesh(iw.EXPORT / "props" / "SM_Calibration.glb", f"{iw.GAME_ROOT}/Props", "SM_Calibration")
frame = iw.Frame(cal)
world = json.loads((iw.EXPORT / "world.json").read_text())
sp = next((s for s in world["setpieces"] if s["id"] == "mazar-e-quaid"), None)
east, south = (sp["east"], sp["south"]) if sp else (-1001.0, -4602.0)
log(f"mazar at ({east},{south})")

rt = unreal.RenderingLibrary.create_render_target2d(WCTX, 960, 600, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0))
c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
c.set_editor_property("texture_target", rt)
c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
c.set_editor_property("fov_angle", 70.0)
pp = unreal.PostProcessSettings()
pp.set_editor_property("override_auto_exposure_method", True)
pp.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pp.set_editor_property("override_auto_exposure_bias", True)
pp.set_editor_property("auto_exposure_bias", -11.0)
c.set_editor_property("post_process_settings", pp)

# orbit the Mazar at ~70 m out, 28 m up, looking slightly down at it
import math as _m
for i, ang in enumerate((35, 125, 215)):
    rad = _m.radians(ang)
    ox, oy = _m.cos(rad) * 70.0, _m.sin(rad) * 70.0
    loc = frame.vec(east + ox, south + oy, 28.0)
    cap.set_actor_location(loc, False, False)
    # yaw to face the Mazar centre
    yaw = _m.degrees(_m.atan2(-oy, -ox))
    cap.set_actor_rotation(unreal.Rotator(pitch=-12.0, yaw=yaw, roll=0.0), False)
    c.capture_scene()
    unreal.RenderingLibrary.export_render_target(WCTX, rt, str(OUT), f"mazar_{i}.png")
    log(f"wrote mazar_{i}.png (ang {ang})")
log("DONE mazar check")
