"""Headless minimap-exposure probe. Spawns a top-down ortho SceneCapture2D over Saddar exactly like
the in-game minimap, and dumps the render target to PNG at several exposure settings so we can pick
the value that is neither white-blown nor black. SceneCapture->RT->PNG renders reliably headless
(unlike viewport HighResShot)."""
import os, sys, json
from pathlib import Path
import unreal

REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"] = "1"
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw

OUT = Path("/private/tmp/claude-501/-Users-soomro-Desktop-Projects-GTA-Pakistan/dc7bd79a-db23-42e1-a1b4-06bdbf906612/scratchpad/minimap_test")
OUT.mkdir(parents=True, exist_ok=True)
def log(m): unreal.log(f"[expo-test] {m}")

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")

cal = iw.import_mesh(iw.EXPORT / "props" / "SM_Calibration.glb", f"{iw.GAME_ROOT}/Props", "SM_Calibration")
frame = iw.Frame(cal)
world = json.loads((iw.EXPORT / "world.json").read_text())
saddar = next((r["center"] for r in world["regions"] if r["id"] == "karachi-saddar"), [0, 0])
loc = frame.vec(saddar[0], saddar[1], 120.0)      # 120 m above the city centre
log(f"saddar center world={saddar} -> loc={loc}")

WCTX = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
rt = unreal.RenderingLibrary.create_render_target2d(WCTX, 320, 320, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SceneCapture2D, loc)
c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
c.set_editor_property("texture_target", rt)
c.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
c.set_editor_property("ortho_width", 26000.0)
c.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_actor_rotation(unreal.Rotator(pitch=-90.0, yaw=0.0, roll=0.0), False)

def shot(name, setup):
    pp = unreal.PostProcessSettings()
    setup(pp)
    c.set_editor_property("post_process_settings", pp)
    c.capture_scene()
    unreal.RenderingLibrary.export_render_target(WCTX, rt, str(OUT), f"{name}.png")
    log(f"wrote {name}.png")

def ov(pp, name, value):
    pp.set_editor_property(f"override_{name}", True)
    pp.set_editor_property(name, value)

def manual(bias):
    def f(pp):
        ov(pp, "auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL)
        ov(pp, "auto_exposure_apply_physical_camera_exposure", False)
        ov(pp, "auto_exposure_bias", float(bias))
        ov(pp, "bloom_intensity", 0.0)
    return f

def histlock(ev):
    def f(pp):
        ov(pp, "auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
        ov(pp, "auto_exposure_min_brightness", float(ev))
        ov(pp, "auto_exposure_max_brightness", float(ev))
        ov(pp, "auto_exposure_bias", 0.6)
        ov(pp, "bloom_intensity", 0.0)
    return f

for b in (-16, -14, -12, -10, -8, 0):
    shot(f"manual_{b:+d}", manual(b))
for ev in (11, 12, 13, 14, 15):
    shot(f"hist_ev{ev}", histlock(ev))
log("DONE exposure probe")
