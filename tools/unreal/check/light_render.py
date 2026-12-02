"""Light check (saves nothing): Burns Road + Mazar shots with the sun where the game puts it.
JR_LOOK=1 applies hero_place.look() first (the new light); without it the level renders as saved.
Logs the current sun / sky / fog / atmosphere / post values as [jr] lines.
  tools/unreal/check/render.sh light_render.py light_before
  JR_LOOK=1 tools/unreal/check/render.sh light_render.py light_after"""
import json, math, os, sys, time, unreal
sys.dont_write_bytecode = True
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"; sys.path.insert(0, REPO + "/tools/unreal")
import importlib, hero_place; importlib.reload(hero_place)
OUT = os.environ["JR_OUT"]; os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
L = json.load(open(REPO + "/build/hero/burns_road/layout.json")); line = L["line"]
def at(d):
    acc = 0
    for (x0, y0), (x1, y1) in zip(line[:-1], line[1:]):
        l = math.hypot(x1 - x0, y1 - y0)
        if acc + l >= d: t = (d - acc) / l; return (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t), ((x1 - x0) / l, (y1 - y0) / l)
        acc += l
    return tuple(line[-1]), (0, -1)
def street(d, off, h, ahead, so, th):
    p, t = at(d); n = (t[1], -t[0]); p2, t2 = at(d + ahead); n2 = (t2[1], -t2[0])
    return (p[0] + n[0] * off, p[1] + n[1] * off, h), (p2[0] + n2[0] * so, p2[1] + n2[1] * so, th)
MZ = (-1000.6, -4601.6)
# name: camera (e, s, up) m, target (e, s, up) m, fov
SHOTS = [("br_street", *street(30, 1.5, 1.8, 30, 0, 4.2), 74), ("br_shops", *street(60, 2.2, 1.75, 4, -7.5, 2.3), 66),
         ("br_up", *street(150, 0, 1.7, 9, -6, 9), 84), ("br_walk", *street(190, 6.1, 1.8, 16, 5.6, 2.6), 74),
         ("mazar", (MZ[0] + 150, MZ[1] + 170, 78), (MZ[0], MZ[1], 18), 65), ("mazar_ground", (MZ[0] + 120, MZ[1] + 20, 17), (MZ[0], MZ[1], 14), 65)]
names = os.environ.get("JR_SHOTS") or ",".join(s[0] for s in SHOTS); SHOTS = [s for s in SHOTS if s[0] in names.split(",")]
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(); WPL = unreal.WorldPartitionBlueprintLibrary
xs = [p[0] for p in line]; ys = [p[1] for p in line]
for b in [((min(xs) - 500, min(ys) - 500), (max(xs) + 500, max(ys) + 500)), ((MZ[0] - 900, MZ[1] - 900), (MZ[0] + 900, MZ[1] + 900))]:
    r = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector(b[0][0] * 100, b[0][1] * 100, -500000), unreal.Vector(b[1][0] * 100, b[1][1] * 100, 500000)))
    r = r[1] if isinstance(r, tuple) else r; WPL.load_actors([d.get_editor_property("guid") for d in r]); log(f"loaded {len(r)}")
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
def g(o, *ks):
    out = []
    for k in ks:
        try: out.append(f"{k}={o.get_editor_property(k)}")
        except Exception: out.append(f"{k}=?")
    return " ".join(out)
def dump(tag):
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            log(f"{tag} sun {a.get_actor_rotation()} " + g(a.get_component_by_class(unreal.DirectionalLightComponent), "intensity", "temperature", "light_source_angle", "indirect_lighting_intensity", "contact_shadow_length"))
        elif isinstance(a, unreal.SkyLight):
            log(f"{tag} sky " + g(a.get_component_by_class(unreal.SkyLightComponent), "intensity", "lower_hemisphere_color", "real_time_capture"))
        elif isinstance(a, unreal.ExponentialHeightFog):
            log(f"{tag} fog " + g(a.get_component_by_class(unreal.ExponentialHeightFogComponent), "fog_density", "fog_height_falloff", "fog_inscattering_luminance", "directional_inscattering_luminance", "start_distance", "fog_max_opacity", "fog_cutoff_distance", "end_distance", "inscattering_color_cubemap"))
        elif isinstance(a, unreal.SkyAtmosphere):
            log(f"{tag} atm " + g(a.get_component_by_class(unreal.SkyAtmosphereComponent), "rayleigh_scattering_scale", "rayleigh_scattering", "mie_scattering_scale", "mie_absorption_scale", "mie_anisotropy", "multi_scattering_factor", "other_absorption_scale", "ground_albedo", "sky_luminance_factor", "bottom_radius", "atmosphere_height"))
        elif isinstance(a, unreal.PostProcessVolume) and a.get_actor_label() == "PostProcess":
            log(f"{tag} post " + g(a.get_editor_property("settings"), "auto_exposure_bias", "color_saturation", "color_contrast", "color_gain_shadows", "color_gain_highlights", "ambient_occlusion_intensity", "ambient_occlusion_radius", "white_temp"))
        elif isinstance(a, unreal.VolumetricCloud):
            log(f"{tag} cloud " + g(a.get_component_by_class(unreal.VolumetricCloudComponent), "sky_light_cloud_bottom_occlusion", "ground_albedo", "layer_bottom_altitude", "layer_height"))
        elif a.get_class().get_name() == "JinnistanWeather":
            log(f"{tag} weather " + g(a, "time_of_day", "noon_elevation", "preset"))
dump("saved")
if os.environ.get("JR_LOOK") == "1":
    hero_place.look(); dump("new")
if os.environ.get("JR_NOCLOUD") == "1":     # test only: see the bare sky atmosphere
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.VolumetricCloud): a.get_component_by_class(unreal.VolumetricCloudComponent).set_visibility(False); log("clouds hidden")
# the sun as AJinnistanWeather::ApplySun puts it in the game (the editor does not tick that actor)
wa = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "JinnistanWeather"]
tod = wa[0].get_editor_property("time_of_day") if wa else 16.5; noon = wa[0].get_editor_property("noon_elevation") if wa else 62.0
ph = (tod - 6) / 12; el = math.sin(ph * math.pi) * noon; az = 90 + ph * 180
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(max(0.0, min(1.0, (x - a) / (b - a))))
TEMP = (float(os.environ["JR_TEMP_LO"]), float(os.environ["JR_TEMP_HI"])) if os.environ.get("JR_TEMP_LO") else (3400.0, 6000.0)
for a in eas.get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-max(el, -10), yaw=az), False)
        a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("temperature", TEMP[0] + (TEMP[1] - TEMP[0]) * ss(0, 35, el))
log(f"game sun: {tod:.2f} h, elevation {el:.1f}, azimuth {az:.1f}")
for cmd in ("r.ScreenPercentage 100", "DisableAllScreenMessages", "r.Nanite.Streaming.StreamingPoolSize 768", "sg.ShadowQuality 3", "sg.GlobalIlluminationQuality 3", "sg.TextureQuality 3"): unreal.SystemLibrary.execute_console_command(W, cmd)
rt = unreal.RenderingLibrary.create_render_target2d(W, 1600, 900, unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 0)); c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k, v in (("texture_target", rt), ("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR), ("capture_every_frame", True), ("always_persist_rendering_state", True)): c.set_editor_property(k, v)
S = {"i": 0, "f": 0, "t0": time.time()}
def aim(i):
    n, A, B, fov = SHOTS[i]; A = unreal.Vector(*[q * 100 for q in A]); B = unreal.Vector(*[q * 100 for q in B])
    rot = unreal.MathLibrary.find_look_at_rotation(A, B); c.set_editor_property("fov_angle", float(fov)); cap.set_actor_location_and_rotation(A, rot, False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(A, rot)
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
