"""Read-only tour of the saved city facades: loads the cells around build/city/cams.json, renders every camera with the
sun where the game puts it, and at the first street camera measures the editor frame time with the facades shown and
hidden. Saves nothing.   tools/city/ue_check.sh city_tour.py city_tour"""
import json, math, os, time, unreal
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
CAMS = json.load(open(os.environ.get("JR_CAMS", REPO + "/build/city/cams.json")))
PL = [x for x in os.environ.get("JR_PLACES", "").split(",") if x]
if PL: CAMS = [c for c in CAMS if c["name"].split("_")[0] in PL]
RAD = float(os.environ.get("JR_RADIUS", 700))
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
done = set()
for c in CAMS:
    e, s = c["pos"][0], c["pos"][1]
    k = (round(e / 300), round(s / 300))
    if k in done: continue
    done.add(k)
    r = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector((e - RAD) * 100, (s - RAD) * 100, -500000), unreal.Vector((e + RAD) * 100, (s + RAD) * 100, 500000)))
    r = r[1] if isinstance(r, tuple) else r; WPL.load_actors([d.get_editor_property("guid") for d in r])
log(f"loaded around {len(done)} spots; CityFacades actors loaded {sum(a.get_actor_label().startswith('CityFacades_') for a in eas.get_all_level_actors())}")
wa = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "JinnistanWeather"]
tod = wa[0].get_editor_property("time_of_day") if wa else 16.5; noon = wa[0].get_editor_property("noon_elevation") if wa else 62.0
ph = (tod - 6) / 12; el = math.sin(ph * math.pi) * noon; az = 90 + ph * 180
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-max(el, -10), yaw=az), False)
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages", "r.Nanite.Streaming.StreamingPoolSize 768", "sg.ShadowQuality 3", "sg.GlobalIlluminationQuality 3", "sg.TextureQuality 3"):
    unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); cc = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True)): cc.set_editor_property(k, v)
facades = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("CityFacades_")]
S = {"i": 0, "f": 0, "t0": time.time(), "perf": None, "dts": []}
def aim(i):
    c = CAMS[i]; A = unreal.Vector(*[q * 100 for q in c["pos"]]); B = unreal.Vector(*[q * 100 for q in c["target"]])
    rot = unreal.MathLibrary.find_look_at_rotation(A, B); cc.set_editor_property("fov_angle", float(c["fov"])); cap.set_actor_location_and_rotation(A, rot, False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
aim(0); FIRST = float(os.environ.get("JR_FIRST", 180))
def tick(dt):
    try:
        S["f"] += 1
        if S["perf"] is not None:                                  # frame-time measurement at the first street camera
            ph_, n0 = S["perf"]
            S["dts"].append(dt)
            if len(S["dts"]) >= 240:
                d = sorted(S["dts"][40:]); log(f"PERF facades {'shown' if ph_ == 0 else 'hidden'}: median frame {d[len(d) // 2] * 1000:.1f} ms")
                S["dts"] = []
                if ph_ == 0:
                    for a in facades: a.set_is_temporarily_hidden_in_editor(True)
                    S["perf"] = (1, 0)
                else:
                    for a in facades: a.set_is_temporarily_hidden_in_editor(False)
                    S["perf"] = None; cc.set_editor_property("capture_every_frame", True); S["f"] = 0; S["t0"] = time.time()
                    if S["i"] < len(CAMS): aim(S["i"])
            return
        if S["f"] < 150 or time.time() - S["t0"] < (FIRST if S["i"] == 0 else 30): return
        name = CAMS[S["i"]]["name"]
        cc.capture_scene(); unreal.RenderingLibrary.export_render_target(W, rt, OUT, name + ".png"); log(f"wrote {name} {S['f']}")
        if S["i"] == 0 and os.environ.get("JR_PERF", "1") == "1" and S.get("perf_done") is None:
            S["perf_done"] = True; cc.set_editor_property("capture_every_frame", False); S["perf"] = (0, 0); S["dts"] = []
        S["i"] += 1; S["f"] = 0; S["t0"] = time.time()
        if S["i"] >= len(CAMS): unreal.unregister_slate_post_tick_callback(H); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
        elif S["perf"] is None: aim(S["i"])
    except Exception as e:
        log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(H); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
H = unreal.register_slate_post_tick_callback(tick); log("ready")
