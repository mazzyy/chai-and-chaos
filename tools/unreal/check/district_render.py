import json, math, os, sys, time, unreal
sys.dont_write_bytecode = True
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"; sys.path.insert(0, REPO + "/tools/unreal")
import importlib, district_place; importlib.reload(district_place)
STREET = os.environ.get("JINNISTAN_STREET", "dha_district")
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
L = json.load(open(REPO + f"/build/hero/{STREET}/layout.json")); line = L["line"]
def at(d):
    acc = 0
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        l = math.hypot(x1 - x0, y1 - y0)
        if acc + l >= d: t = (d - acc) / l; return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), ((x1 - x0) / l, (y1 - y0) / l)
        acc += l
    return tuple(line[-1]), (0, -1)
# name: along, side offset, height, look ahead, look side, look height, fov
# shots come from layout.json (same numbers as the Blender preview; the last value is a lens in mm -> field of view)
SH = {k: tuple(v[:6]) + (math.degrees(2 * math.atan(18.0 / v[6])),) for k, v in L.get("shots", {}).items()}
names = [n for n in (os.environ.get("JR_SHOTS") or ",".join(SH)).split(",")]
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
WPL = unreal.WorldPartitionBlueprintLibrary
CO = L.get("corridors") or [L["corridor"]]; xs = [p[0] for c_ in CO for p in c_]; ys = [p[1] for c_ in CO for p in c_]
b = unreal.Box(unreal.Vector((min(xs) - 300) * 100, (min(ys) - 300) * 100, -500000), unreal.Vector((max(xs) + 300) * 100, (max(ys) + 300) * 100, 500000))
r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r]); log(f"loaded {len(r)}")
(None if os.environ.get('JR_BEFORE') else district_place.place())     # never saves here
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages", "r.Nanite.Streaming.StreamingPoolSize 768", "sg.ShadowQuality 3", "sg.GlobalIlluminationQuality 3", "sg.TextureQuality 3"): unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True)): c.set_editor_property(k, v)
S = {"i": 0, "f": 0, "t0": time.time()}
CAMS = {c["name"]: c for c in L.get("cams", [])}
def aim(i):
    if names[i] in CAMS:                                         # fixed camera from layout.json (world metres)
        cm = CAMS[names[i]]; A = unreal.Vector(*[v * 100 for v in cm["pos"]]); B = unreal.Vector(*[v * 100 for v in cm["target"]])
        rot = unreal.MathLibrary.find_look_at_rotation(A, B); c.set_editor_property("fov_angle", float(math.degrees(2 * math.atan(18.0 / cm.get("lens", 24)))))
        cap.set_actor_location_and_rotation(A, rot, False, False); unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot); return
    d, off, h, ahead, so, th, fov = SH[names[i]]; p, t = at(d); n = (-t[1], t[0]); p2, t2 = at(d + ahead); n2 = (-t2[1], t2[0])
    A = unreal.Vector((p[0] + n[0] * off) * 100, (p[1] + n[1] * off) * 100, h * 100); B = unreal.Vector((p2[0] + n2[0] * so) * 100, (p2[1] + n2[1] * so) * 100, th * 100)
    rot = unreal.MathLibrary.find_look_at_rotation(A, B); c.set_editor_property("fov_angle", float(fov)); cap.set_actor_location_and_rotation(A, rot, False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
aim(0); FIRST = float(os.environ.get("JR_FIRST", 150))
def tick(dt):
    try:
        S["f"] += 1
        if S["f"] < 150 or time.time() - S["t0"] < (FIRST if S["i"] == 0 else 16): return
        c.capture_scene(); unreal.RenderingLibrary.export_render_target(W, rt, OUT, names[S["i"]] + ".png"); log(f"wrote {names[S['i']]} {S['f']}")
        S["i"] += 1; S["f"] = 0; S["t0"] = time.time()
        if S["i"] >= len(names): unreal.unregister_slate_post_tick_callback(H); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
        else: aim(S["i"])
    except Exception as e:
        log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(H); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
H = unreal.register_slate_post_tick_callback(tick); log("ready")
