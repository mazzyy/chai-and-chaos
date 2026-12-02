import os, sys, time, unreal
sys.dont_write_bytecode = True
sys.path.insert(0, "/Users/soomro/Desktop/Projects/GTA Pakistan/tools/unreal")
import hero_place
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
SH = [("preedy", (-2075, -1948, 1.8), (-2110, -1977, 4)), ("empress", (-1500, -2010, 2.0), (-1440, -2096, 12)), ("saddar", (-2010, -1400, 25), (-1960, -1440, 4))]
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); WPL = unreal.WorldPartitionBlueprintLibrary
r = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector(-270000, -260000, -500000), unreal.Vector(-100000, -100000, 500000))); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r]); log(f"loaded {len(r)}"); hero_place.look()
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages"): unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True), ("fov_angle", 78.0)): c.set_editor_property(k, v)
chunks = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("SM_Chunk")]
def dfoff():
    for a in chunks: a.get_component_by_class(unreal.StaticMeshComponent).set_editor_property("affect_distance_field_lighting", False)
def resid():
    sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    for a in chunks:
        m = a.get_component_by_class(unreal.StaticMeshComponent).static_mesh; ns = m.get_editor_property("nanite_settings"); ns.set_editor_property("target_minimum_residency_in_kb", 4096); sub.set_nanite_settings(m, ns, apply_changes=True)
JOBS = [("base", i) for i in range(3)] + [("dfoff", i) for i in range(3)] + [("resid", i) for i in range(3)]
S = {"i": 0, "f": 0, "t0": time.time()}
def aim(i):
    st, k = JOBS[i]
    if k == 0 and st == "dfoff": dfoff()
    if k == 0 and st == "resid": t = time.time(); resid(); log(f"resid {len(chunks)} chunks {time.time()-t:.0f}s")
    n, A, B = SH[k]; A = unreal.Vector(*[x * 100 for x in A]); B = unreal.Vector(*[x * 100 for x in B]); rot = unreal.MathLibrary.find_look_at_rotation(A, B)
    cap.set_actor_location_and_rotation(A, rot, False, False); unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
aim(0)
def tick(dt):
    try:
        S["f"] += 1; st, k = JOBS[S["i"]]
        if S["f"] < 150 or time.time() - S["t0"] < (90 if S["i"] == 0 else 35 if k == 0 else 16): return
        c.capture_scene(); unreal.RenderingLibrary.export_render_target(W, rt, OUT, f"{SH[k][0]}_{st}.png"); log(f"wrote {st} {k}")
        S["i"] += 1; S["f"] = 0; S["t0"] = time.time()
        if S["i"] >= len(JOBS): unreal.unregister_slate_post_tick_callback(H); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
        else: aim(S["i"])
    except Exception as e:
        log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(H); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
H = unreal.register_slate_post_tick_callback(tick); log("ready")
