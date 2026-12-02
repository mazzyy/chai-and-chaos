"""Put a hero street into the OPEN level: swap stripped chunk meshes, remove instances under it, spawn the hero meshes, set
the light / ground look. Saves only when JINNISTAN_SAVE=1 (user approval first). Used by hero_render.py for unsaved previews."""
import json
import os
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
STREET = os.environ.get("JINNISTAN_STREET", "burns_road")
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
GAME = "/Game/Jinnistan"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log(f"[hero-place] {m}")


def inside(poly, x, y):
    r, j = False, len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            r = not r
        j = i
    return r


def near(poly, x, y, d):
    """inside, or within d metres of an edge"""
    if inside(poly, x, y):
        return True
    j = len(poly) - 1
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[j], poly[i]
        l2 = (bx - ax) ** 2 + (by - ay) ** 2
        t = 0 if l2 == 0 else max(0, min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l2))
        if (ax + t * (bx - ax) - x) ** 2 + (ay + t * (by - ay) - y) ** 2 < d * d:
            return True
        j = i
    return False


def place():
    L = json.loads((REPO / "build/hero" / STREET / "layout.json").read_text())
    strip = json.loads((REPO / "build/hero" / STREET / "strip/strip.json").read_text())
    O = L["origin"]
    xs = [p[0] for p in L["corridor"]]; ys = [p[1] for p in L["corridor"]]
    bx = (min(xs) - 60, min(ys) - 60, max(xs) + 60, max(ys) + 60)
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    swapped = 0
    for s in strip:
        nm = f"{s['name']}_{STREET}"
        mesh = EAL.load_asset(f"{GAME}/Hero/{STREET}/Strip/{nm}/StaticMeshes/{nm}")
        a = actors.get(s["name"])
        if a and mesh:
            sc = a.get_component_by_class(unreal.StaticMeshComponent)
            a.modify(); sc.modify()
            sc.set_editor_property("static_mesh", mesh)
            swapped += 1
        else:
            unreal.log_warning(f"[hero-place] not swapped {s['name']} actor={bool(a)} mesh={bool(mesh)}")
    removed = 0
    for lbl, a in actors.items():
        if lbl.startswith("Props_"):
            for comp in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
                kill = []
                for i in range(comp.get_instance_count()):
                    r = comp.get_instance_transform(i, True)
                    t = r[1] if isinstance(r, tuple) else r
                    x, y = t.translation.x / 100, t.translation.y / 100
                    if bx[0] < x < bx[2] and bx[1] < y < bx[3] and (inside(L["corridor"], x, y) or any(near(c, x, y, 1.6) for c in L["clear"])):
                        kill.append(i)
                if kill:
                    a.modify(); comp.modify()
                    comp.remove_instances(kill)
                    removed += len(kill)
        elif lbl in ("SetPiece_saddar3", "SetPiece_saddar5") or lbl.startswith(f"HERO_{STREET}_"):
            eas.destroy_actor(a)
    n = 0
    for name in L["meshes"]:
        mesh = EAL.load_asset(f"{GAME}/Hero/{STREET}/{name}/StaticMeshes/{name}")
        if not mesh:
            unreal.log_warning(f"[hero-place] missing {name}")
            continue
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(O[0] * 100, O[1] * 100, 0))
        a.set_actor_label(f"HERO_{STREET}_{name}")
        a.set_folder_path(f"Jinnistan/Hero/{STREET}")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        if name in ("BR_Poles", "BR_Clutter"):
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        if not name.startswith("BR_Proxy"):       # coarse distance fields of detailed meshes blacken Lumen light; BR_Proxy volumes stand in
            c.set_editor_property("affect_distance_field_lighting", False)
        n += 1
    ex = 0
    for i, x in enumerate(L.get("extras", [])):
        if x["kind"] == "preview" and os.environ.get("JINNISTAN_PREVIEW") != "1":
            continue                                              # vehicles / trees wait for the user's approval
        mesh = EAL.load_asset(x["mesh"])
        if not mesh:
            unreal.log_warning(f"[hero-place] missing {x['mesh']}")
            continue
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(x["e"] * 100, x["s"] * 100, x["up"] * 100))
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=x["yaw"]), False)
        a.set_actor_scale3d(unreal.Vector(x["scale"], x["scale"], x["scale"]))
        a.set_actor_label(f"HERO_{STREET}_x{i:03d}_{mesh.get_name()}")
        a.set_folder_path(f"Jinnistan/Hero/{STREET}/Extras")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("ld_max_draw_distance", 25000.0)
        if "Tree" in mesh.get_name():
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        ex += 1
    log(f"{ex} extras placed")
    log(f"{swapped}/{len(strip)} chunk meshes swapped, {removed} instances removed, {n} hero meshes placed")


# Soft Karachi daylight (reference videos): pale dusty sky, bright haze, low contrast, deep but soft shade under balconies.
# The haze covers the whole sky, so FOG_COLOR sets how bright the sky looks.
# FOG_COLOR must match the Clear preset in JinnistanWeather.cpp (the game re-sets the fog colour every frame).
FOG_COLOR = (1.22, 1.20, 1.15)


def look():
    """pale, hazy, less saturated light + grey paving instead of red brick (whole city)"""
    def setp(o, **k):
        for a, v in k.items():
            try:
                o.set_editor_property(a, v)
            except Exception as e:
                unreal.log_warning(f"[hero-place] {a}: {e}")
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.DirectionalLight):
            # wider sun disc = softer shadow edges; less bounce so the shade under balconies stays deep
            setp(a.get_component_by_class(unreal.DirectionalLightComponent), temperature=5900.0, light_source_angle=1.8, indirect_lighting_intensity=1.2,
                 volumetric_scattering_intensity=1.0, contact_shadow_length=0.06)
        elif isinstance(a, unreal.SkyLight):
            setp(a.get_component_by_class(unreal.SkyLightComponent), intensity=1.6, lower_hemisphere_color=unreal.LinearColor(.36, .33, .29, 1))
        elif isinstance(a, unreal.SkyAtmosphere):
            # a bit less blue (Rayleigh) plus 3x the dust (Mie) spread wide, more multiple scattering, sandy planet ground and a
            # brighter sky dome = a pale, milky sky. More Mie than this (0.04) turns the distant city orange.
            # Leave other_absorption_scale (ozone) at the engine default 0.00188: 0.4 turns the whole scene deep blue.
            setp(a.get_component_by_class(unreal.SkyAtmosphereComponent), rayleigh_scattering_scale=0.028,
                 rayleigh_scattering=unreal.LinearColor(.175, .41, 1.0, 1), mie_scattering_scale=0.025, mie_absorption_scale=0.0002,
                 mie_anisotropy=0.5, multi_scattering_factor=1.8, ground_albedo=unreal.Color(r=190, g=176, b=150, a=255),
                 sky_luminance_factor=unreal.LinearColor(2.2, 2.2, 2.2, 1))   # brighter sky dome only (not the sun)
        elif isinstance(a, unreal.VolumetricCloud):
            # few, thin, light clouds in a dusty sky (the engine's default cloud was a thick grey ceiling). The engine
            # instance is copied into the project so nothing on the engine install changes.
            cc = a.get_component_by_class(unreal.VolumetricCloudComponent)
            mi_path = f"{GAME}/Materials/MI_CloudsHaze"
            mi = EAL.load_asset(mi_path) if EAL.does_asset_exist(mi_path) else \
                EAL.duplicate_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst", mi_path)
            if mi:
                MEL.set_material_instance_scalar_parameter_value(mi, "Cloud_GlobalCoverage", -0.42)
                MEL.set_material_instance_scalar_parameter_value(mi, "Cloud_GlobalDensity", 0.004)
                MEL.update_material_instance(mi)
                setp(cc, material=mi)
            setp(cc, layer_height=5.0, sky_light_cloud_bottom_occlusion=0.15, ground_albedo=unreal.Color(r=200, g=188, b=168, a=255))
        elif isinstance(a, unreal.ExponentialHeightFog):
            c = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            setp(c, fog_density=0.016, fog_height_falloff=0.09, volumetric_fog_albedo=unreal.Color(r=236, g=230, b=218, a=255),
                 directional_inscattering_luminance=unreal.LinearColor(.55, .48, .36, 1), directional_inscattering_exponent=6.0)
            for p in ("fog_inscattering_luminance", "fog_inscattering_color"):
                try:
                    c.set_editor_property(p, unreal.LinearColor(*FOG_COLOR, 1)); break
                except Exception:
                    pass
        elif isinstance(a, unreal.PostProcessVolume) and a.get_actor_label() == "PostProcess":
            s = a.get_editor_property("settings")
            # no blanket shadow lift (it made the shade murky); AO with a wider radius darkens under balconies and awnings instead
            for k, v in dict(white_temp=6500.0, color_saturation=unreal.Vector4(.82, .82, .82, 1), color_contrast=unreal.Vector4(.94, .94, .94, 1),
                             color_gain_highlights=unreal.Vector4(.98, .97, .95, 1), color_gain_shadows=unreal.Vector4(1.0, 1.0, 1.0, 1),
                             ambient_occlusion_intensity=.85, ambient_occlusion_radius=200.0, auto_exposure_bias=.5, scene_fringe_intensity=0.0,
                             vignette_intensity=.15, bloom_intensity=.4).items():
                s.set_editor_property(f"override_{k}", True)
                s.set_editor_property(k, v)
            a.set_editor_property("settings", s)
    pav = EAL.load_asset(f"{GAME}/Materials/Instances/MI_Paving")
    # plain slabs for the whole city: the stained photo slabs stay on Burns Road only (never on the Mazar paths)
    for k, t in (("BaseColorTex", "T_Hero_paving_c"), ("NormalTex", "T_Hero_paving_n"), ("RoughnessTex", "T_Hero_slabs_m")):
        if k != "RoughnessTex":                                   # M_Surface samples roughness as linear colour; keep the old one
            MEL.set_material_instance_texture_parameter_value(pav, k, EAL.load_asset(f"{GAME}/Hero/Textures/{t}"))
    MEL.update_material_instance(pav)
    dry = EAL.load_asset(f"{GAME}/Hero/Textures/T_Hero_drygrass_c")
    if dry:
        gr = EAL.load_asset(f"{GAME}/Materials/Instances/MI_Grass")
        MEL.set_material_instance_texture_parameter_value(gr, "BaseColorTex", dry)
        MEL.set_material_instance_scalar_parameter_value(gr, "RoughnessScale", 2.2)   # no white glitter against the sun
        MEL.update_material_instance(gr)
    log("look applied")


def save():
    if os.environ.get("JINNISTAN_SAVE") == "1":
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        log("SAVED")
    else:
        log("not saved (preview)")
