"""Close-up check of the ordinary OSM city buildings (not Burns Road / Clifton). Saves nothing.
For each place it finds a street spot by line traces (ground below, buildings close on both sides, a long open
view along the street) and shoots a street view + an oblique facade view, with the sun where the game puts it.
The chosen cameras are written to build/check/city_cams.json and re-used next time, so before/after match.
  tools/unreal/check/render.sh city_render.py <output-name> [shots]"""
import json, math, os, time, unreal
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
CAMS = REPO + "/build/check/city_cams.json"
def log(m): unreal.log(f"[jr] {m}")
# fast-travel spots (JinnistanPlayerController Places[], metres east, south); Burns Road and Clifton left out on purpose
PLACES = {"saddar": (-2006.4, -1436.3), "empress": (-1438.7, -2096.1), "jamshed": (-1078.3, -4618.3),
          "seaview": (-580.2, 6574.1), "airport": (5443.4, -3506.5)}
R = 320.0
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); WPL = unreal.WorldPartitionBlueprintLibrary
for n, (e, s) in PLACES.items():
    r = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector((e - R - 300) * 100, (s - R - 300) * 100, -500000), unreal.Vector((e + R + 300) * 100, (s + R + 300) * 100, 500000)))
    r = r[1] if isinstance(r, tuple) else r; WPL.load_actors([d.get_editor_property("guid") for d in r]); log(f"{n}: loaded {len(r)}")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
CH = unreal.TraceTypeQuery.TRACE_TYPE_QUERY1
def trace(a, b):
    """distance (m) to the first hit and the hit point (m), or (None, None)"""
    h = unreal.SystemLibrary.line_trace_single(W, unreal.Vector(*[q * 100 for q in a]), unreal.Vector(*[q * 100 for q in b]), CH, True, [], unreal.DrawDebugTrace.NONE, True)
    if h is None: return None, None
    t = h.to_tuple()
    if not t[0]: return None, None
    p = t[5]; return t[3] / 100.0, (p.x / 100.0, p.y / 100.0, p.z / 100.0)
def find(name, e0, s0):
    best = None
    for gx in range(-int(R), int(R) + 1, 16):
        for gy in range(-int(R), int(R) + 1, 16):
            e, s = e0 + gx, s0 + gy
            d, p = trace((e, s, 150), (e, s, -20))
            if d is None or p[2] > 0.6: continue                      # roof, tank or tree: not street level
            z = p[2] + 1.7
            dist = []
            for i in range(36):
                a = math.radians(i * 10); dd, _ = trace((e, s, z), (e + math.cos(a) * 140, s + math.sin(a) * 140, z)); dist.append(dd if dd is not None else 140.0)
            for i in range(36):
                along, l, rr = dist[i], dist[(i + 9) % 36], dist[(i + 27) % 36]
                if along < 60 or not (4 < l < 22 and 4 < rr < 22): continue
                sc = min(along, 140) - 2.0 * (l + rr) - 0.02 * (gx * gx + gy * gy) ** 0.5
                if best is None or sc > best[0]: best = (sc, e, s, z, i, l, rr)
    if best is None: log(f"{name}: no street spot found"); return []
    sc, e, s, z, i, l, rr = best; a = math.radians(i * 10)
    side = (i + 9) % 36 if l < rr else (i + 27) % 36                   # the nearer wall
    # oblique view of the nearer wall: turn 40 degrees from straight-at-the-wall toward the open street
    fa = math.radians(side * 10) + (math.radians(-40) if side == (i + 9) % 36 else math.radians(40))
    _, wp = trace((e, s, z), (e + math.cos(fa) * 80, s + math.sin(fa) * 80, z))
    wp = wp or (e + math.cos(fa) * 15, s + math.sin(fa) * 15, z)
    log(f"{name}: spot ({e:.0f}, {s:.0f}) dir {i * 10} along view, walls {l:.1f} / {rr:.1f} m")
    return [(f"{name}_street", (e, s, z), (e + math.cos(a) * 40, s + math.sin(a) * 40, z + 3.5), 72),
            (f"{name}_facade", (e, s, z), (wp[0], wp[1], z + 5.0), 62)]
if os.path.exists(CAMS):
    SHOTS = [tuple(x) for x in json.load(open(CAMS))]; log(f"re-using {len(SHOTS)} cameras from city_cams.json")
else:
    t0 = time.time(); SHOTS = []
    for n, (e, s) in PLACES.items(): SHOTS += find(n, e, s)
    json.dump(SHOTS, open(CAMS, "w"), indent=1); log(f"found {len(SHOTS)} cameras in {time.time() - t0:.0f}s")
only = os.environ.get("JR_SHOTS")
if only: SHOTS = [x for x in SHOTS if x[0] in only.split(",")]
# sun as AJinnistanWeather::ApplySun puts it in the game at the actor's time of day
wa = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "JinnistanWeather"]
tod = wa[0].get_editor_property("time_of_day") if wa else 16.5; noon = wa[0].get_editor_property("noon_elevation") if wa else 62.0
ph = (tod - 6) / 12; el = math.sin(ph * math.pi) * noon; az = 90 + ph * 180
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(max(0.0, min(1.0, (x - a) / (b - a))))
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-max(el, -10), yaw=az), False)
        a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("temperature", 3400.0 + 2600.0 * ss(0, 35, el))
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages", "r.Nanite.Streaming.StreamingPoolSize 768", "sg.ShadowQuality 3", "sg.GlobalIlluminationQuality 3", "sg.TextureQuality 3"):
    unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True)): c.set_editor_property(k, v)
S = {"i": 0, "f": 0, "t0": time.time()}
def aim(i):
    n, A, B, fov = SHOTS[i]; A = unreal.Vector(*[q * 100 for q in A]); B = unreal.Vector(*[q * 100 for q in B])
    rot = unreal.MathLibrary.find_look_at_rotation(A, B); c.set_editor_property("fov_angle", float(fov)); cap.set_actor_location_and_rotation(A, rot, False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
if not SHOTS: log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
else:
    aim(0); FIRST = float(os.environ.get("JR_FIRST", 150))
    def tick(dt):
        try:
            S["f"] += 1
            if S["f"] < 150 or time.time() - S["t0"] < (FIRST if S["i"] == 0 else 25): return
            c.capture_scene(); unreal.RenderingLibrary.export_render_target(W, rt, OUT, SHOTS[S["i"]][0] + ".png"); log(f"wrote {SHOTS[S['i']][0]} {S['f']}")
            S["i"] += 1; S["f"] = 0; S["t0"] = time.time()
            if S["i"] >= len(SHOTS): unreal.unregister_slate_post_tick_callback(H); log("DONE"); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
            else: aim(S["i"])
        except Exception as e:
            log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(H); unreal.SystemLibrary.execute_console_command(W, "QUIT_EDITOR")
    H = unreal.register_slate_post_tick_callback(tick); log("ready")
