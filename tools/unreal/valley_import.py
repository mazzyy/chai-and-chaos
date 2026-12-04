"""Import the forest valley (tools/city/valley_*.py) as NEW assets under /Game/Jinnistan/Valley, touches no level:
  Materials  M_ValleyTerrain (meadow / forest floor / rock / dirt path / wet mud blended by the vertex colour, metre UVs),
             M_ValleyWater (dark still water, moving ripples), M_VL_<scan material> for the Poly Haven plants and rocks,
             M_VegLeafPink (blossom variant of the neem leaves), M_BladeGold (golden variant of the grass blades)
  Terrain    VT_* (core, 2 m) and VR_* (hills, 16 m), Nanite, complex collision
  Water      VW_lake, VW_stream          Kit  VK_* (MI_Hero_wood)        Meshes  VG_* (plants, rocks)
Run headless: tools/unreal/check/headless.sh "$PWD/tools/unreal/valley_import.py" valley_import"""
import json
import os
import sys
from pathlib import Path
import unreal
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402
iw.FORCE_REIMPORT = True
EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
R = "/Game/Jinnistan/Valley"
V = REPO / "build" / "city" / "valley"
GT = "assets/raw/forest/green/tex/"
LAYERS = [("grass", GT + "forrest_ground_01/forrest_ground_01_", "diff_2k.jpg", 4.0, (.58, .95, .36)),
          ("forest", GT + "forrest_ground_01/forrest_ground_01_", "diff_2k.jpg", 2.6, (.42, .6, .3)),
          ("rock", GT + "mossy_rock/mossy_rock_", "diff_2k.jpg", 8.0, (1, 1, 1)),
          ("dirt", GT + "rocky_trail/rocky_trail_", "diff_2k.jpg", 3.0, (1, .95, .88)),
          ("mud", GT + "brown_mud_03/brown_mud_03_", "diff_2k.jpg", 3.0, (.8, .78, .72))]
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
errors = []
TEX = {}


def log(m):
    unreal.log(f"[valley-import] {m}")


def tex(rel, kind):
    if not rel:
        return None
    if rel in TEX:
        return TEX[rel]
    name = "T_VL_" + Path(rel).stem.replace("-", "_")
    iw.import_file(REPO / rel, f"{R}/Textures", name)
    t = EAL.load_asset(f"{R}/Textures/{name}")
    if t is None:
        errors.append(f"texture {rel}"); return None
    if kind != "c":
        t.set_editor_property("srgb", False)
    if kind == "n":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("flip_green_channel", True)
    elif kind == "m":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    elif kind == "a":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    EAL.save_loaded_asset(t)
    TEX[rel] = t
    return t


def shared(node):
    try:
        node.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    except Exception:
        pass
    return node


def terrain_material():
    mat = iw.new_material("M_ValleyTerrain", f"{R}/Materials")
    mat.set_editor_property("used_with_nanite", True)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    uv = X(unreal.MaterialExpressionTextureCoordinate, -1800, 0, coordinate_index=0)
    vc = X(unreal.MaterialExpressionVertexColor, -1800, 400)
    cols, nors, arms = [], [], []
    for k, (name, base, diff, tile, tint) in enumerate(LAYERS):
        y = -600 + k * 360
        sc = X(unreal.MaterialExpressionMultiply, -1600, y, const_b=1.0 / tile)
        MEL.connect_material_expressions(uv, "", sc, "A")
        c = shared(X(unreal.MaterialExpressionTextureSample, -1400, y, texture=tex(base + diff, "c")))
        n = shared(X(unreal.MaterialExpressionTextureSample, -1400, y + 120, texture=tex(base + "nor_gl_2k.jpg", "n"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL))
        a = shared(X(unreal.MaterialExpressionTextureSample, -1400, y + 240, texture=tex(base + "arm_2k.jpg", "m"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS))
        for node in (c, n, a):
            MEL.connect_material_expressions(sc, "", node, "UVs")
        t = X(unreal.MaterialExpressionMultiply, -1150, y)
        MEL.connect_material_expressions(c, "RGB", t, "A")
        MEL.connect_material_expressions(X(unreal.MaterialExpressionConstant3Vector, -1300, y + 60, constant=unreal.LinearColor(*tint, 1)), "", t, "B")
        cols.append(t); nors.append(n); arms.append(a)
    def blend(items, pin, x0):
        cur = items[0]
        for layer, ch in ((1, "A"), (3, "G"), (4, "B"), (2, "R")):         # forest floor, dirt path, mud, rock
            l = X(unreal.MaterialExpressionLinearInterpolate, x0, -200 + layer * 120)
            MEL.connect_material_expressions(cur, pin, l, "A")
            MEL.connect_material_expressions(items[layer], pin, l, "B")
            MEL.connect_material_expressions(vc, ch, l, "Alpha")
            cur, pin = l, ""
        return cur
    MEL.connect_material_property(blend(cols, "", -900), "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(blend(nors, "RGB", -700), "", MP.MP_NORMAL)
    rough = blend(arms, "G", -500)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def water_material():
    mat = iw.new_material("M_ValleyWater", f"{R}/Materials")
    mat.set_editor_property("used_with_nanite", True)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    wn = EAL.load_asset(f"{iw.GAME_ROOT}/Textures/T_water_n")
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant3Vector, -400, -100, constant=unreal.LinearColor(.012, .035, .04, 1)), "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -400, 50, r=.04), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -400, 120, r=.6), "", MP.MP_SPECULAR)
    if wn:
        uv = X(unreal.MaterialExpressionTextureCoordinate, -1000, 300, coordinate_index=0)
        p1 = X(unreal.MaterialExpressionPanner, -800, 250, speed_x=.01, speed_y=.006)
        p2 = X(unreal.MaterialExpressionPanner, -800, 450, speed_x=-.007, speed_y=.009)
        MEL.connect_material_expressions(uv, "", p1, "Coordinate")
        s2 = X(unreal.MaterialExpressionMultiply, -900, 450, const_b=2.3); MEL.connect_material_expressions(uv, "", s2, "A"); MEL.connect_material_expressions(s2, "", p2, "Coordinate")
        n1 = X(unreal.MaterialExpressionTextureSample, -600, 250, texture=wn, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        n2 = X(unreal.MaterialExpressionTextureSample, -600, 450, texture=wn, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_expressions(p1, "", n1, "UVs"); MEL.connect_material_expressions(p2, "", n2, "UVs")
        ad = X(unreal.MaterialExpressionAdd, -350, 350); MEL.connect_material_expressions(n1, "RGB", ad, "A"); MEL.connect_material_expressions(n2, "RGB", ad, "B")
        fl = X(unreal.MaterialExpressionMultiply, -200, 350)
        MEL.connect_material_expressions(ad, "", fl, "A")
        MEL.connect_material_expressions(X(unreal.MaterialExpressionConstant3Vector, -350, 500, constant=unreal.LinearColor(.18, .18, 1, 1)), "", fl, "B")
        MEL.connect_material_property(fl, "", MP.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def plant_material(name, spec, tint_override=None):
    """as the project's working foliage (tools/unreal/nature_build.py): masked, two-sided foliage, world-space vertex
    normals (baked crown normals), colour lifted per instance; opaque scans (rocks, stump) plain lit"""
    leaf = bool(spec.get("alpha"))
    mat = iw.new_material(name, f"{R}/Materials")
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", leaf)):
        mat.set_editor_property(k, v)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    c = X(unreal.MaterialExpressionTextureSample, -900, -100, texture=tex(spec["diff"], "c"))
    tint = X(unreal.MaterialExpressionConstant3Vector, -900, 120, constant=unreal.LinearColor(*(tint_override or spec["tint"]), 1))
    pr = X(unreal.MaterialExpressionPerInstanceRandom, -900, 220)
    code = ("float g = dot(T, float3(.3,.59,.11)); return lerp(g.xxx, T, 0.9) * K * lerp(1.0, 1.45, R);" if leaf else "return T * K * lerp(.9, 1.1, R);")
    col = iw.custom(mat, -600, 0, code, ["T", "K", "R"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "colour")
    MEL.connect_material_expressions(c, "RGB", col, "T"); MEL.connect_material_expressions(tint, "", col, "K"); MEL.connect_material_expressions(pr, "", col, "R")
    MEL.connect_material_property(col, "", MP.MP_BASE_COLOR)
    arm = tex(spec.get("arm"), "m")
    if arm:
        a = X(unreal.MaterialExpressionTextureSample, -900, 350, texture=arm, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        MEL.connect_material_property(a, "G", MP.MP_ROUGHNESS)
    if leaf:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        mat.set_editor_property("tangent_space_normal", False)
        al = X(unreal.MaterialExpressionTextureSample, -900, 550, texture=tex(spec["alpha"], "a"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE)
        MEL.connect_material_property(al, "R", MP.MP_OPACITY_MASK)
        MEL.connect_material_property(X(unreal.MaterialExpressionVertexNormalWS, -600, 700), "", MP.MP_NORMAL)
        sc = iw.custom(mat, -350, 250, "return C * float3(0.9, 1.0, 0.45) * 0.55;", ["C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "light through leaf")
        MEL.connect_material_expressions(col, "", sc, "C"); MEL.connect_material_property(sc, "", MP.MP_SUBSURFACE_COLOR)
        MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -350, 450, r=.25), "", MP.MP_SPECULAR)
    else:
        n = tex(spec.get("nor"), "n")
        if n:
            MEL.connect_material_property(X(unreal.MaterialExpressionTextureSample, -900, 700, texture=n, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL), "RGB", MP.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def variant_materials():
    """pink blossom leaves (neem leaf geometry), golden grass blades"""
    out = {}
    leaf_t = EAL.load_asset("/Game/Jinnistan/Hero/vegetation/Textures/T_Veg_pve_leaf")
    m = iw.new_material("M_VegLeafPink", f"{R}/Materials")
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", True)):
        m.set_editor_property(k, v)
    X = lambda cls, x, y, **k: iw.expr(m, cls, x, y, **k)
    s = X(unreal.MaterialExpressionTextureSample, -700, 0, texture=leaf_t)
    pr = X(unreal.MaterialExpressionPerInstanceRandom, -700, 200)
    c = iw.custom(m, -400, 0, "float g = dot(T, float3(.3,.59,.11)); float3 p = lerp(float3(.92,.36,.58), float3(.98,.62,.78), R); return p * (0.55 + g * 1.6);",
                  ["T", "R"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "blossom")
    MEL.connect_material_expressions(s, "RGB", c, "T"); MEL.connect_material_expressions(pr, "", c, "R")
    MEL.connect_material_property(c, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -400, 300, r=.7), "", MP.MP_ROUGHNESS)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    out["pink"] = m
    g = iw.new_material("M_BladeGold", f"{R}/Materials")
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", True)):
        g.set_editor_property(k, v)
    g.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    X = lambda cls, x, y, **k: iw.expr(g, cls, x, y, **k)
    vc = X(unreal.MaterialExpressionVertexColor, -700, 0); pr = X(unreal.MaterialExpressionPerInstanceRandom, -700, 200)
    c = iw.custom(g, -400, 0, "float l = dot(T, float3(.3,.59,.11)); return lerp(float3(.50,.38,.13), float3(.70,.58,.26), saturate(l * 1.6)) * lerp(.85, 1.2, R);",
                  ["T", "R"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "gold")
    MEL.connect_material_expressions(vc, "", c, "T"); MEL.connect_material_expressions(pr, "", c, "R")
    MEL.connect_material_property(c, "", MP.MP_BASE_COLOR)
    sc = iw.custom(g, -200, 200, "return C * 0.5;", ["C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "through")
    MEL.connect_material_expressions(c, "", sc, "C"); MEL.connect_material_property(sc, "", MP.MP_SUBSURFACE_COLOR)
    g.set_editor_property("tangent_space_normal", False)
    MEL.connect_material_property(X(unreal.MaterialExpressionVertexNormalWS, -400, 400), "", MP.MP_NORMAL)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -400, 500, r=.8), "", MP.MP_ROUGHNESS)
    MEL.recompile_material(g); EAL.save_loaded_asset(g)
    out["gold"] = g
    out.update(lush_materials())
    return out


def foliage_mat(name, texture, masked, code, subsurface=.55):
    """two-sided foliage, world-space vertex normals (project rule: else the back sides go black), per-instance colour"""
    m = iw.new_material(name, f"{R}/Materials")
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", True)):
        m.set_editor_property(k, v)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("tangent_space_normal", False)
    X = lambda cls, x, y, **k: iw.expr(m, cls, x, y, **k)
    if texture:
        t, pin = X(unreal.MaterialExpressionTextureSample, -800, 0, texture=texture), "RGB"
    else:
        t, pin = X(unreal.MaterialExpressionVertexColor, -800, 0), ""
    pr = X(unreal.MaterialExpressionPerInstanceRandom, -800, 250)
    c = iw.custom(m, -450, 0, code, ["T", "R"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "colour")
    MEL.connect_material_expressions(t, pin, c, "T"); MEL.connect_material_expressions(pr, "", c, "R")
    MEL.connect_material_property(c, "", MP.MP_BASE_COLOR)
    if masked:
        MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    sc = iw.custom(m, -200, 200, f"return C * float3(0.85, 1.0, 0.5) * {subsurface};", ["C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "light through leaf")
    MEL.connect_material_expressions(c, "", sc, "C"); MEL.connect_material_property(sc, "", MP.MP_SUBSURFACE_COLOR)
    MEL.connect_material_property(X(unreal.MaterialExpressionVertexNormalWS, -450, 500), "", MP.MP_NORMAL)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -450, 400, r=.72), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -450, 450, r=.25), "", MP.MP_SPECULAR)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return m


def lush_materials():
    """the valley is wet and green (owner's reference): greener leaves for both tree kinds, green grass blades"""
    out = {}
    out["lush_tr"] = foliage_mat("M_VegLeafLush", EAL.load_asset("/Game/Jinnistan/Hero/vegetation/Textures/T_Veg_pve_leaf"), False,
                                 "float g = dot(T, float3(.3,.59,.11)); return max(lerp(g.xxx, T, 1.25), 0) * float3(.40, .66, .25) * lerp(.8, 1.2, R);")
    out["lush_nt"] = foliage_mat("M_NeemLeafLush", EAL.load_asset("/Game/Jinnistan/Hero/Textures/T_Hero_leaf"), True,
                                 "float g = dot(T, float3(.3,.59,.11)); return max(lerp(g.xxx, T, 1.15), 0) * float3(.70, .98, .58) * lerp(.8, 1.25, R);")
    out["green"] = foliage_mat("M_BladeGreen", None, False,
                               "float l = dot(T, float3(.3,.59,.11)); float3 g = lerp(float3(.09,.20,.045), float3(.30,.50,.13), saturate(l * 1.7)); return lerp(T, g, .7) * lerp(.85, 1.2, R);", .5)
    return out


def bring(path, dest, mats, nanite, collision="none", fresh=True):
    if fresh and EAL.does_directory_exist(f"{dest}/{path.stem}"):
        EAL.delete_directory(f"{dest}/{path.stem}")
    mesh = iw.import_mesh(path, f"{dest}/{path.stem}", path.stem)
    if not mesh:
        errors.append(f"not imported {path.name}"); return None
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name"))
        m = mats.get(slot) or next((v for k, v in mats.items() if k.lower() == slot.lower()), None)
        if m is None:
            errors.append(f"{path.stem}: no material for slot {slot}")
        else:
            mesh.set_material(i, m)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    try:
        sub.remove_collisions(mesh)
        if collision == "complex":
            iw.complex_collision(mesh)
        elif collision == "capsule":
            sub.add_simple_collisions(mesh, unreal.ScriptingCollisionShapeType.CAPSULE)
    except Exception as e:
        errors.append(f"collision {path.stem}: {e}")
    EAL.save_loaded_asset(mesh)
    return mesh


def main():
    terr = terrain_material(); water = water_material()
    specs = json.loads((V / "materials.json").read_text())
    pm = {name: plant_material(f"M_VL_{name}", s) for name, s in specs.items()}
    blue = {name: plant_material(f"M_VL_{name}_blue", s, (.55, .8, 2.1)) for name, s in specs.items() if "periwinkle" in name and s.get("alpha")}
    if os.environ.get("VALLEY_ONLY") == "kit":                          # second pass: lush variants, rebuilt boardwalks
        var = variant_materials()
        wood = EAL.load_asset(f"{iw.GAME_ROOT}/Hero/Materials/MI_Hero_wood")
        k = [f.stem for f in sorted((V / "kit").glob("VK_*.glb")) if bring(f, f"{R}/Kit", {"wood": wood}, True, "complex", fresh=False)]
        EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
        log(f"ALL DONE (variants {sorted(var)}, kit {k}), {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))
        return
    if os.environ.get("VALLEY_ONLY") == "materials":                    # meshes are placed: materials rebuilt in place only
        EAL.save_directory(f"{R}/Materials", only_if_is_dirty=True, recursive=True)
        log(f"ALL DONE (materials only), {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))
        return
    var = variant_materials()
    log(f"materials: terrain, water, {len(pm)} plant, {len(blue)} blue, {sorted(var)}; {len(TEX)} textures")
    n = 0
    for f in sorted((V / "terrain").glob("*.glb")):
        if bring(f, f"{R}/Terrain", {"vterrain": terr}, True, "complex"):
            n += 1
        if n % 16 == 0:
            unreal.SystemLibrary.collect_garbage()
    log(f"terrain tiles {n}")
    for f in sorted((V / "water").glob("*.glb")):
        bring(f, f"{R}/Water", {"water": water}, True)
    wood = EAL.load_asset(f"{iw.GAME_ROOT}/Hero/Materials/MI_Hero_wood")
    for f in sorted((V / "kit").glob("VK_*.glb")):
        bring(f, f"{R}/Kit", {"wood": wood}, True, "complex")
    k = 0
    for f in sorted((V / "meshes").glob("VG_*.glb")):
        role = f.stem.split("_")[1]
        if bring(f, f"{R}/Meshes", pm, role not in ("grass", "flower"), "complex" if role in ("rock", "boulder", "stump") else "none"):
            k += 1
    log(f"plant / rock meshes {k}")
    EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
    log(f"ALL DONE, {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))


main()
