"""Make the imported Karachi level look modern: run INSIDE the open Unreal editor, on L_Karachi.

  Tools > Execute Python Script...  ->  pick this file   (no restart needed; safe to run again)

What it changes (all with Unreal's own features, nothing downloaded):
  1. light:  warm late-afternoon sun (colour temperature, soft shadows, contact shadows, cloud shadows,
             light shafts), real-time sky light
  2. air:    dusty Karachi sky (Sky Atmosphere with more aerosol/Mie haze), volumetric height fog,
             volumetric clouds
  3. camera: one unbound post-process volume: Lumen global illumination + reflections, histogram
             auto-exposure, ambient occlusion, gentle bloom, filmic colour grade, a little grain
  4. surfaces: rebuilds M_Surface (roads, pavements, ground) with anti-tiling (two scales blended),
             large-scale colour variation, and wetness + puddles from MPC_Weather.Wetness (0 dry .. 1 soaked)
  5. saves the level and the changed assets

Weather by hand for now: open /Game/Jinnistan/Materials/MPC_Weather and change Wetness, or move the Sun.
"""
import unreal

GAME_ROOT = "/Game/Jinnistan"
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def log(msg):
    unreal.log(f"[jinnistan-look] {msg}")


def actors():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def find(label, cls=None):
    for a in actors():
        if a.get_actor_label() == label and (cls is None or isinstance(a, cls)):
            return a
    return None


def spawn(cls, label, loc=unreal.Vector(0, 0, 0)):
    a = find(label, cls)
    if a is None:
        a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(cls, loc)
        a.set_actor_label(label)
    return a


def setp(obj, **props):
    """Set editor properties, skipping any this engine version doesn't have."""
    for k, v in props.items():
        try:
            obj.set_editor_property(k, v)
        except Exception as e:
            unreal.log_warning(f"[jinnistan-look] {obj.get_name()}.{k}: {e}")


# --------------------------------------------------------------------- light
def light_and_air():
    sun = spawn(unreal.DirectionalLight, "Sun", unreal.Vector(0, 0, 50000))
    sun.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=-31.0, yaw=212.0), False)   # late afternoon, from the south-west
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(lc, atmosphere_sun_light=True, intensity=75000.0,   # lux: real afternoon sun (physical exposure)
         use_temperature=True, temperature=5200.0,
         light_source_angle=0.6, cast_shadows=True, contact_shadow_length=0.04, cast_cloud_shadows=True,
         cloud_shadow_strength=0.6, enable_light_shaft_bloom=True, bloom_scale=0.15, bloom_threshold=6.0,
         cast_volumetric_shadow=True, volumetric_scattering_intensity=1.2)

    atm = spawn(unreal.SkyAtmosphere, "SkyAtmosphere")
    ac = atm.get_component_by_class(unreal.SkyAtmosphereComponent)
    # coastal desert city: more aerosols (Mie) -> hazy, warm horizon; slightly dustier ozone-free tint
    setp(ac, mie_scattering_scale=0.0085, mie_absorption_scale=0.0012, mie_anisotropy=0.8,
         mie_exponential_distribution=1.6, aerial_pespective_view_distance_scale=1.4,
         height_fog_contribution=1.0)

    sky = spawn(unreal.SkyLight, "SkyLight", unreal.Vector(0, 0, 1000))
    slc = sky.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    setp(slc, real_time_capture=True, intensity=1.0, lower_hemisphere_is_black=False,
         lower_hemisphere_color=unreal.LinearColor(0.32, 0.27, 0.21, 1.0))

    fog = spawn(unreal.ExponentialHeightFog, "Haze")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    setp(fc, fog_density=0.011, fog_height_falloff=0.11,
         volumetric_fog_scattering_distribution=0.55, volumetric_fog_extinction_scale=0.9,
         volumetric_fog_distance=9000.0, start_distance=200.0)
    for prop in ("enable_volumetric_fog", "volumetric_fog", "b_enable_volumetric_fog"):   # named differently across UE 5.x
        try:
            fc.set_editor_property(prop, True)
            break
        except Exception:
            continue
    try:
        fc.set_volumetric_fog(True)
    except Exception:
        pass
    for prop in ("fog_inscattering_luminance", "fog_inscattering_color"):
        try:
            fc.set_editor_property(prop, unreal.LinearColor(0.62, 0.53, 0.42, 1.0))
            break
        except Exception:
            continue
    setp(fc, volumetric_fog_albedo=unreal.Color(r=230, g=214, b=190, a=255))

    try:
        spawn(unreal.VolumetricCloud, "Clouds")
    except Exception as e:
        unreal.log_warning(f"[jinnistan-look] clouds: {e}")
    log("sun, sky, haze, clouds set")


# -------------------------------------------------------------- post-process
def post_process():
    ppv = spawn(unreal.PostProcessVolume, "PostProcess")
    setp(ppv, unbound=True, priority=1.0)
    s = ppv.get_editor_property("settings")

    def ov(name, value):
        try:
            s.set_editor_property(f"override_{name}", True)
            s.set_editor_property(name, value)
        except Exception as e:
            unreal.log_warning(f"[jinnistan-look] post {name}: {e}")
    ov("dynamic_global_illumination_method", unreal.DynamicGlobalIlluminationMethod.LUMEN)
    ov("reflection_method", unreal.ReflectionMethod.LUMEN)
    ov("lumen_scene_lighting_quality", 1.0)
    ov("lumen_final_gather_quality", 1.0)
    ov("lumen_scene_view_distance", 20000.0)
    ov("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
    ov("auto_exposure_min_brightness", 2.0)       # EV100: lets the camera adapt from moonlit night ...
    ov("auto_exposure_max_brightness", 15.0)      # ... to bright midday
    ov("auto_exposure_bias", 0.6)                 # a touch brighter than physical, like a game camera
    ov("auto_exposure_speed_up", 2.0)
    ov("auto_exposure_speed_down", 1.0)
    ov("bloom_intensity", 0.45)
    ov("bloom_threshold", 1.0)
    ov("ambient_occlusion_intensity", 0.55)
    ov("ambient_occlusion_radius", 120.0)
    ov("vignette_intensity", 0.28)
    ov("film_grain_intensity", 0.06)
    ov("scene_fringe_intensity", 0.15)            # a touch of lens chromatic aberration
    ov("motion_blur_amount", 0.25)
    # filmic grade: warm highlights, slightly cool shadows, a bit more contrast and colour
    ov("white_temp", 6200.0)
    ov("color_saturation", unreal.Vector4(1.06, 1.04, 1.0, 1.0))
    ov("color_contrast", unreal.Vector4(1.08, 1.08, 1.08, 1.0))
    ov("color_gain_highlights", unreal.Vector4(1.04, 1.0, 0.94, 1.0))
    ov("color_gain_shadows", unreal.Vector4(0.95, 0.98, 1.04, 1.0))
    ppv.set_editor_property("settings", s)
    log("post-process: Lumen GI + reflections, exposure, grade")


# ------------------------------------------------------------------ surfaces
def weather_collection():
    path = f"{GAME_ROOT}/Materials/MPC_Weather"
    if EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    mpc = ASSET_TOOLS.create_asset("MPC_Weather", f"{GAME_ROOT}/Materials", unreal.MaterialParameterCollection,
                                   unreal.MaterialParameterCollectionFactoryNew())
    params = []
    for name, val in (("Wetness", 0.0), ("Dust", 0.3)):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        p.set_editor_property("default_value", val)
        params.append(p)
    mpc.set_editor_property("scalar_parameters", params)
    EAL.save_loaded_asset(mpc)
    return mpc


def rebuild_surface(mpc):
    """M_Surface keeps its parameter names, so every MI_Asphalt / MI_Paving / ... keeps working."""
    mat = EAL.load_asset(f"{GAME_ROOT}/Materials/M_Surface")
    if not mat:
        unreal.log_warning("[jinnistan-look] M_Surface not found; run import_world.py first")
        return
    old = {}
    for n in ("BaseColorTex", "NormalTex", "RoughnessTex"):
        try:
            old[n] = MEL.get_material_default_texture_parameter_value(mat, n)
        except Exception:
            old[n] = None
    MEL.delete_all_material_expressions(mat)

    def E(cls, x, y, **props):
        e = MEL.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    def C(a, ao, b, bi):
        MEL.connect_material_expressions(a, ao, b, bi)

    uv = E(unreal.MaterialExpressionTextureCoordinate, -1600, 0, coordinate_index=0)
    uv_far = E(unreal.MaterialExpressionTextureCoordinate, -1600, 250, coordinate_index=0, u_tiling=0.217, v_tiling=0.217)
    tc = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, -300, parameter_name="BaseColorTex", texture=old["BaseColorTex"])
    tc2 = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, -50, parameter_name="BaseColorTex", texture=old["BaseColorTex"])
    tn = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, 200, parameter_name="NormalTex", texture=old["NormalTex"],
           sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tr = E(unreal.MaterialExpressionTextureSampleParameter2D, -1300, 450, parameter_name="RoughnessTex", texture=old["RoughnessTex"],
           sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for t in (tc, tn, tr):
        C(uv, "", t, "UVs")
    C(uv_far, "", tc2, "UVs")
    # anti-tiling: blend the texture with itself at ~4.6x the scale
    mix = E(unreal.MaterialExpressionLinearInterpolate, -1000, -200)
    C(tc, "RGB", mix, "A"); C(tc2, "RGB", mix, "B")
    k = E(unreal.MaterialExpressionConstant, -1150, -150, r=0.35)
    C(k, "", mix, "Alpha")
    # large-scale variation (sun-bleached / dirty patches), world-aligned so it ignores tile seams
    wp = E(unreal.MaterialExpressionWorldPosition, -1600, 650)
    macro = E(unreal.MaterialExpressionNoise, -1300, 700, scale=0.0012, levels=3, output_min=0.82, output_max=1.12, quality=1)
    C(wp, "", macro, "Position")
    vc = E(unreal.MaterialExpressionVertexColor, -1000, -450)
    m1 = E(unreal.MaterialExpressionMultiply, -800, -250)
    C(mix, "", m1, "A"); C(vc, "", m1, "B")
    m2 = E(unreal.MaterialExpressionMultiply, -650, -250)
    C(m1, "", m2, "A"); C(macro, "", m2, "B")
    # wetness from the weather collection: darker, glossier, puddles on flat ground
    wet = E(unreal.MaterialExpressionCollectionParameter, -1300, 950, collection=mpc, parameter_name="Wetness")
    nrm_ws = E(unreal.MaterialExpressionVertexNormalWS, -1300, 1100)
    up = E(unreal.MaterialExpressionComponentMask, -1100, 1100, r=False, g=False, b=True, a=False)
    C(nrm_ws, "", up, "")
    pn = E(unreal.MaterialExpressionNoise, -1300, 1250, scale=0.006, levels=2, output_min=0.0, output_max=1.0, quality=1)
    C(wp, "", pn, "Position")
    # puddle = saturate((noise + wet - 1.15) * 6) * flatness
    add = E(unreal.MaterialExpressionAdd, -1000, 1200)
    C(pn, "", add, "A"); C(wet, "", add, "B")
    sub = E(unreal.MaterialExpressionSubtract, -880, 1200, const_b=1.15)
    C(add, "", sub, "A")
    gain = E(unreal.MaterialExpressionMultiply, -760, 1200, const_b=6.0)
    C(sub, "", gain, "A")
    sat = E(unreal.MaterialExpressionSaturate, -640, 1200)
    C(gain, "", sat, "")
    flat = E(unreal.MaterialExpressionPower, -900, 1100, const_exponent=8.0)
    C(up, "", flat, "Base")
    puddle = E(unreal.MaterialExpressionMultiply, -520, 1150)
    C(sat, "", puddle, "A"); C(flat, "", puddle, "B")
    darken = E(unreal.MaterialExpressionLinearInterpolate, -500, -250, const_a=1.0, const_b=0.55)
    C(wet, "", darken, "Alpha")
    base = E(unreal.MaterialExpressionMultiply, -350, -250)
    C(m2, "", base, "A"); C(darken, "", base, "B")
    rk = E(unreal.MaterialExpressionScalarParameter, -1000, 550, parameter_name="RoughnessScale", default_value=1.0)
    rmul = E(unreal.MaterialExpressionMultiply, -800, 500)
    C(tr, "R", rmul, "A"); C(rk, "", rmul, "B")
    wet_r = E(unreal.MaterialExpressionMultiply, -650, 650, const_b=0.45)
    C(wet, "", wet_r, "A")
    gloss = E(unreal.MaterialExpressionMax, -500, 700)
    C(wet_r, "", gloss, "A"); C(puddle, "", gloss, "B")
    rough = E(unreal.MaterialExpressionLinearInterpolate, -350, 500, const_b=0.06)
    C(rmul, "", rough, "A"); C(gloss, "", rough, "Alpha")
    flatn = E(unreal.MaterialExpressionConstant3Vector, -650, 250, constant=unreal.LinearColor(0, 0, 1, 1))
    nl = E(unreal.MaterialExpressionLinearInterpolate, -350, 200)
    C(tn, "RGB", nl, "A"); C(flatn, "", nl, "B"); C(puddle, "", nl, "Alpha")
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(nl, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    log("M_Surface rebuilt: anti-tiling, macro variation, wetness + puddles (MPC_Weather.Wetness)")


def main():
    with unreal.ScopedSlowTask(4, "Jinnistan: upgrading the look") as t:
        t.make_dialog(True)
        t.enter_progress_frame(1, "Sun, sky, haze, clouds")
        light_and_air()
        t.enter_progress_frame(1, "Camera: Lumen, exposure, grade")
        post_process()
        t.enter_progress_frame(1, "Road and ground materials")
        rebuild_surface(weather_collection())
        t.enter_progress_frame(1, "Saving")
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        EAL.save_directory(f"{GAME_ROOT}/Materials", only_if_is_dirty=True, recursive=True)
    log("done")


main()
