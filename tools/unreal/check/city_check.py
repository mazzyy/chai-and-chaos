"""Unreal check of the 3D city facades on one block (saves nothing): loads the block, runs city_place.place(area),
checks a sample of instances against the plan, then renders the cameras of build/city/preview/layout.json
(the same views as the Blender preview) with the sun where the game puts it.
  JR_AREA=e0,s0,e1,s1 tools/unreal/check/render.sh city_check.py city_ue"""
import json, math, os, sys, time, unreal
sys.dont_write_bytecode = True
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"; sys.path.insert(0, REPO + "/tools/unreal")
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
AREA = [float(x) for x in os.environ.get("JR_AREA", "-2560,-1960,-2390,-1790").split(",")]
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); WPL = unreal.WorldPartitionBlueprintLibrary
M = 500
r = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector((AREA[0] - M) * 100, (AREA[1] - M) * 100, -500000), unreal.Vector((AREA[2] + M) * 100, (AREA[3] + M) * 100, 500000)))
r = r[1] if isinstance(r, tuple) else r; WPL.load_actors([d.get_editor_property("guid") for d in r]); log(f"loaded {len(r)} actors")
import importlib, city_place; importlib.reload(city_place)
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
try:
    res = city_place.place(AREA)
    log(f"place result {res}")
except Exception as e:
    log(f"PLACE FAILED {e}"); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR"); raise
def check():
    # ---- check: every placed instance against the plan entry it came from
    plan = json.load(open(REPO + "/build/city/plan.json"))
    want = {}
    for us in plan["chunks"].values():
        for u in us:
            if AREA[0] <= u[1] <= AREA[2] and AREA[1] <= u[2] <= AREA[3]:   # same grouping and order as city_place.place_units
                want.setdefault((math.floor(u[1] / city_place.CELL_M), math.floor(u[2] / city_place.CELL_M), u[0]), []).append(u)
    got, worst_p, worst_y, bad_tint = 0, 0.0, 0.0, 0
    for a in eas.get_all_level_actors():
        if not a.get_actor_label().startswith("CityFacades_"):
            continue
        cx, cz = (int(v) for v in a.get_actor_label().split("_")[1:3])
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            name = comp.get_editor_property("static_mesh").get_name()
            items = want.get((cx, cz, name), [])
            if len(items) != comp.get_instance_count():
                log(f"CHECK count mismatch {cx},{cz} {name}: {comp.get_instance_count()} vs {len(items)}")
                continue
            n = comp.get_instance_count()
            got += n
            for i in range(0, n, max(1, n // 25)):                     # about 25 samples per component
                rr = comp.get_instance_transform(i, True); t = rr[1] if isinstance(rr, tuple) else rr
                u = items[i]
                worst_p = max(worst_p, abs(t.translation.x - u[1] * 100), abs(t.translation.y - u[2] * 100), abs(t.translation.z - u[3] * 100))
                fx = t.rotation.rotator().get_forward_vector()            # unit +X = out of the wall
                nx, ny = math.cos(u[4]), -math.sin(u[4])                  # (east, south)
                worst_y = max(worst_y, math.degrees(math.acos(max(-1, min(1, fx.x * nx + fx.y * ny)))))
    log(f"CHECK instances placed {got:,} / planned {sum(len(v) for v in want.values()):,}; worst position error {worst_p:.2f} cm, worst facing error {worst_y:.3f} deg")
try:
    check()
except Exception as e:
    log(f"CHECK FAILED {e}")
# ---- cameras
L = json.load(open(REPO + "/build/city/preview/layout.json"))
SHOTS = [(c["name"], c["pos"], c["target"], 2 * math.degrees(math.atan(18 / c.get("lens", 24)))) for c in L["cams"]]
wa = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "JinnistanWeather"]
tod = wa[0].get_editor_property("time_of_day") if wa else 16.5; noon = wa[0].get_editor_property("noon_elevation") if wa else 62.0
ph = (tod - 6) / 12; el = math.sin(ph * math.pi) * noon; az = 90 + ph * 180
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-max(el, -10), yaw=az), False)
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages", "r.Nanite.Streaming.StreamingPoolSize 768", "sg.ShadowQuality 3", "sg.GlobalIlluminationQuality 3", "sg.TextureQuality 3"):
    unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True)): c.set_editor_property(k, v)
S = {"i": 0, "f": 0, "t0": time.time()}
def aim(i):
    n, A, B, fov = SHOTS[i]; A = unreal.Vector(A[0] * 100, A[1] * 100, A[2] * 100); B = unreal.Vector(B[0] * 100, B[1] * 100, B[2] * 100)
    rot = unreal.MathLibrary.find_look_at_rotation(A, B); c.set_editor_property("fov_angle", float(fov)); cap.set_actor_location_and_rotation(A, rot, False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
aim(0); FIRST = float(os.environ.get("JR_FIRST", 180))
def tick(dt):
    try:
        S["f"] += 1
        if S["f"] < 150 or time.time() - S["t0"] < (FIRST if S["i"] == 0 else 30): return
        c.capture_scene(); unreal.RenderingLibrary.export_render_target(W, rt, OUT, SHOTS[S["i"]][0] + ".png"); log(f"wrote {SHOTS[S['i']][0]} {S['f']}")
        S["i"] += 1; S["f"] = 0; S["t0"] = time.time()
        if S["i"] >= len(SHOTS): unreal.unregister_slate_post_tick_callback(H); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
        else: aim(S["i"])
    except Exception as e:
        log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(H); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
H = unreal.register_slate_post_tick_callback(tick); log("ready")
