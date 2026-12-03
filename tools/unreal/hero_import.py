"""Import a hero street (build/hero/<street>) as NEW assets under /Game/Jinnistan/Hero. Touches no level and no existing asset.
Run headless: UnrealEditor-Cmd ... -ExecutePythonScript=hero_import.py -nullrhi   (env JINNISTAN_STREET, default burns_road)"""
import json
import os
import sys
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
STREET = os.environ.get("JINNISTAN_STREET", "burns_road")
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

iw.FORCE_REIMPORT = True
EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
ROOT = f"{iw.GAME_ROOT}/Hero"
MATS, TEX, DEST = f"{ROOT}/Materials", f"{ROOT}/Textures", f"{ROOT}/{STREET}"
SRC, TSRC = REPO / "build" / "hero" / STREET, REPO / "assets" / "staging" / "hero" / "tex"
TILE = dict(paint=2.5, plaster=4, plasterold=4, stone=2.4, concrete=4, metal=1.5, shutter=1.28, wood=1.2, fabric=1.5, slabs=2.4, road=8, kerb=2, wpink=4, wteal=4, wochre=4.4, wcream=4, wconc=4, wbase=2.9, shutterp=1.7, louvre=.98, bamboo=.95, awning=1.5, roof=8,
            cwhite=4, cwhite2=4, cgrey=3, ccream=3.3, cslab=2.4, cwood=1.6, cjaali=1.2, verge=3, dust=4, cmarble=2.4)      # Clifton / DHA (owner's images)
ASPECT = dict(shutter=2.0, shutterp=2.0, bamboo=2.0, awning=2.0, louvre=1 / .98, wbase=1.25)
SHIFT = dict(louvre=(0, 1), wbase=(1, 0), slabs=(0, 0), road=(0, 0), roof=(1, 1))
SETNAME = {"kerb": "plasterold"}


def log(m):
    unreal.log(f"[hero-import] {m}")


def tex(fname, kind):
    name = "T_Hero_" + Path(fname).stem
    iw.import_file(TSRC / fname, TEX, name)
    t = EAL.load_asset(f"{TEX}/{name}")
    if kind == "n":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif kind == "m":
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if kind == "m":
        t.set_editor_property("max_texture_size", 1024)
    EAL.save_loaded_asset(t)
    return t


HEAD = """
float2 hcell = float2(UV0.x * 2.6 + UV1.y * 91.0, UV0.y * 0.16);
float2 i = floor(hcell), f = frac(hcell); f = f * f * (3 - 2 * f);
#define HH(p) frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453)
float streak = lerp(lerp(HH(i), HH(i + float2(1, 0)), f.x), lerp(HH(i + float2(0, 1)), HH(i + float2(1, 1)), f.x), f.y);
float2 bc = UV0 * 0.45 + UV1.y * 57.0; float2 bi = floor(bc), bf = frac(bc); bf = bf * bf * (3 - 2 * bf);
float big = lerp(lerp(HH(bi), HH(bi + float2(1, 0)), bf.x), lerp(HH(bi + float2(0, 1)), HH(bi + float2(1, 1)), bf.x), bf.y);
float side = 1 - saturate(abs(NZ) * 2.0);
float damp = saturate(1 - (UV1.x - 0.25) / 1.25) * (0.45 + 0.55 * big) * side;
float run = smoothstep(0.55, 1.0, streak) * (0.4 + 0.6 * big) * side * saturate(UV1.x / 3.0);
float dirt = saturate(((1 - VC.a) * 0.62 + damp * 0.55 + run * 0.42) * DirtK);
"""


def master(name, two_sided=False):
    mat = iw.new_material(name, MATS)
    mat.set_editor_property("used_with_nanite", True)          # a packaged game cannot add this later
    mat.set_editor_property("two_sided", two_sided)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    C = MEL.connect_material_expressions
    uv0 = X(unreal.MaterialExpressionTextureCoordinate, -1500, 0, coordinate_index=0)
    uv1 = X(unreal.MaterialExpressionTextureCoordinate, -1500, 150, coordinate_index=1)
    vc = X(unreal.MaterialExpressionVertexColor, -1500, 300)
    nz = X(unreal.MaterialExpressionVertexNormalWS, -1500, 450)
    nzm = X(unreal.MaterialExpressionComponentMask, -1350, 450, r=False, g=False, b=True, a=False)
    C(nz, "", nzm, "")
    tile = X(unreal.MaterialExpressionScalarParameter, -1500, 600, parameter_name="TileMetres", default_value=4.0)
    dk = X(unreal.MaterialExpressionScalarParameter, -1500, 700, parameter_name="DirtK", default_value=1.0)
    div = X(unreal.MaterialExpressionDivide, -1250, 0)
    C(uv0, "", div, "A"); C(tile, "", div, "B")
    shift = iw.custom(mat, -1120, 0, "return float2(UV.x / A, UV.y) + frac(S.y * float2(13.73, 7.31)) * float2(SU, SV);", ["UV", "S", "A", "SU", "SV"], unreal.CustomMaterialOutputType.CMOT_FLOAT2, "own texture offset per building")
    C(div, "", shift, "UV"); C(uv1, "", shift, "S")
    for pn, dv in (("A", 1.0), ("SU", 1.0), ("SV", 1.0)):
        C(X(unreal.MaterialExpressionScalarParameter, -1300, 120, parameter_name="Tex" + pn, default_value=dv), "", shift, pn)
    tc = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, -300, parameter_name="C", texture=T["plaster"][0])
    tn = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 0, parameter_name="N", texture=T["plaster"][1], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tm = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 300, parameter_name="M", texture=T["plaster"][2], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    for t in (tc, tn, tm):
        C(shift, "", t, "UVs")
    mpc = iw.EAL.load_asset(f"{iw.GAME_ROOT}/Materials/MPC_Weather")
    wet = X(unreal.MaterialExpressionCollectionParameter, -1000, 600, collection=mpc, parameter_name="Wetness")
    vca = X(unreal.MaterialExpressionAppendVector, -1250, 300)
    C(vc, "", vca, "A"); C(vc, "A", vca, "B")
    ins = ["UV0", "UV1", "VC", "NZ", "DirtK", "TC", "TM", "Wet"]
    F3, F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    base = iw.custom(mat, -500, -200, HEAD + """
float3 c = TC * lerp(float3(1, 1, 1), VC.rgb, TM.g);
c *= lerp(0.86, 1.06, big);
float3 grime = c * float3(0.40, 0.36, 0.31) + float3(0.012, 0.010, 0.008);
c = lerp(c, grime, dirt);
float up = saturate(NZ);
c = lerp(c, lerp(c, float3(0.30, 0.27, 0.23), 0.5), up * 0.22 * big);      // settled dust on ledges
return c * lerp(1.0, 0.6, Wet);""", ins, F3, "Hero colour")
    rough = iw.custom(mat, -500, 200, HEAD + "return lerp(saturate(TM.r + dirt * 0.1), 0.28, Wet * 0.7);", ins, F1, "Hero roughness")
    ao = iw.custom(mat, -500, 400, HEAD + "return saturate(1 - TM.b * 0.45);", ins, F1, "Hero AO")
    for c in (base, rough, ao):
        for s, so, p in ((uv0, "", "UV0"), (uv1, "", "UV1"), (vca, "", "VC"), (nzm, "", "NZ"), (dk, "", "DirtK"), (tc, "RGB", "TC"), (tm, "RGB", "TM"), (wet, "", "Wet")):
            C(s, so, c, p)
    MEL.connect_material_property(base, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(tn, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def simple(name, rough, spec=0.5, emissive=0.0, texture=None, two=False, col=None, glow=(.85, .95, 1.0), metal=0.0, emissive_tex=0.0):
    mat = iw.new_material(name, MATS)
    mat.set_editor_property("used_with_nanite", True)          # a packaged game cannot add this later
    mat.set_editor_property("two_sided", two)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    if texture:
        src, pin = X(unreal.MaterialExpressionTextureSample, -500, 0, texture=texture), "RGB"
    elif col:
        src, pin = X(unreal.MaterialExpressionConstant3Vector, -500, 0, constant=unreal.LinearColor(*col, 1)), ""
    else:
        src, pin = X(unreal.MaterialExpressionVertexColor, -500, 0), ""
    MEL.connect_material_property(src, pin, MP.MP_BASE_COLOR)
    for v, p in ((rough, MP.MP_ROUGHNESS), (spec, MP.MP_SPECULAR), (metal, MP.MP_METALLIC)):
        MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -500, 200, r=v), "", p)
    if emissive_tex and texture:                                 # self-lit picture (LED screens)
        k = X(unreal.MaterialExpressionMultiply, -300, 400, const_b=float(emissive_tex))
        MEL.connect_material_expressions(src, "RGB", k, "A")
        MEL.connect_material_property(k, "", MP.MP_EMISSIVE_COLOR)
    if emissive:
        e = X(unreal.MaterialExpressionConstant3Vector, -500, 400, constant=unreal.LinearColor(emissive * glow[0], emissive * glow[1], emissive * glow[2], 1))
        MEL.connect_material_property(e, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def tinted(name, texture):
    """leaf cut-out coloured by the vertex colour (Clifton conocarpus / bougainvillea cards)"""
    mat = iw.new_material(name, MATS)
    for k, v in (("used_with_nanite", True), ("two_sided", True), ("blend_mode", unreal.BlendMode.BLEND_MASKED)):
        mat.set_editor_property(k, v)
    t = iw.expr(mat, unreal.MaterialExpressionTextureSample, -800, 0, texture=texture)
    vc = iw.expr(mat, unreal.MaterialExpressionVertexColor, -800, 300)
    c = iw.custom(mat, -400, 0, "return T * VC.rgb * 1.1;", ["T", "VC"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "tinted leaf")
    MEL.connect_material_expressions(t, "RGB", c, "T"); MEL.connect_material_expressions(vc, "", c, "VC")
    MEL.connect_material_property(c, "", MP.MP_BASE_COLOR); MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    MEL.connect_material_property(iw.expr(mat, unreal.MaterialExpressionConstant, -400, 300, r=.8), "", MP.MP_ROUGHNESS)
    MEL.recompile_material(mat); EAL.save_loaded_asset(mat)
    return mat


def cutout(name, texture, leaf):
    mat = iw.new_material(name, MATS)
    for k, v in (("used_with_nanite", True), ("two_sided", leaf), ("blend_mode", unreal.BlendMode.BLEND_MASKED), ("dither_opacity_mask", not leaf)):
        try:
            mat.set_editor_property(k, v)
        except Exception as e:
            unreal.log_warning(f"[hero-import] {name} {k}: {e}")
    t = iw.expr(mat, unreal.MaterialExpressionTextureSample, -800, 0, texture=texture)
    vc = iw.expr(mat, unreal.MaterialExpressionVertexColor, -800, 300)
    c = iw.custom(mat, -400, 0, "return lerp(dot(T, float3(.3,.59,.11)).xxx, T, 0.8) * (0.55 + VC.g * 4.0);" if leaf else "return T * 0.85;", ["T", "VC"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "cutout")
    MEL.connect_material_expressions(t, "RGB", c, "T"); MEL.connect_material_expressions(vc, "", c, "VC")
    MEL.connect_material_property(c, "", MP.MP_BASE_COLOR); MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    MEL.connect_material_property(iw.expr(mat, unreal.MaterialExpressionConstant, -400, 300, r=.85), "", MP.MP_ROUGHNESS)
    MEL.recompile_material(mat); EAL.save_loaded_asset(mat)
    return mat


T = {}
for s in ("paving", "wpink", "wteal", "wochre", "wcream", "wconc", "wbase", "shutterp", "louvre", "bamboo", "awning", "roof", "paint", "plaster", "plasterold", "stone", "concrete", "metal", "shutter", "wood", "fabric", "slabs", "road",
          "cwhite", "cwhite2", "cgrey", "ccream", "cslab", "cwood", "cjaali", "verge", "dust", "cmarble"):
    T[s] = (tex(f"{s}_c.jpg", "c"), tex(f"{s}_n.jpg", "n"), tex(f"{s}_m.png", "m"))
goods = tex("goods_c.jpg", "c")
log(f"textures in, goods size {goods.blueprint_get_size_x()}")
M1, M2 = master("M_Hero"), master("M_HeroTwoSided", True)
mats = {}
for s, t in TILE.items():
    c, n, m = T[SETNAME.get(s, s)]
    inst = iw.ASSET_TOOLS.create_asset(f"MI_Hero_{s}", MATS, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()) if not EAL.does_asset_exist(f"{MATS}/MI_Hero_{s}") else EAL.load_asset(f"{MATS}/MI_Hero_{s}")
    MEL.set_material_instance_parent(inst, M2 if s in ("fabric", "awning", "bamboo") else M1)
    for k, v in (("C", c), ("N", n), ("M", m)):
        MEL.set_material_instance_texture_parameter_value(inst, k, v)
    MEL.set_material_instance_scalar_parameter_value(inst, "TileMetres", float(t))
    MEL.set_material_instance_scalar_parameter_value(inst, "DirtK", {"cwhite": .5, "cwhite2": .5, "cgrey": .5, "ccream": .35, "cslab": .4, "cwood": .3, "cjaali": .4, "verge": .2, "dust": .3, **{"slabs": .5, "road": .4, "fabric": .6, "paint": .8, "metal": .8, "wpink": .55, "wteal": .5, "wochre": .45, "wcream": .55, "wconc": .45, "stone": .5, "wbase": .2, "shutter": .5, "shutterp": .4, "louvre": .4, "bamboo": .5, "awning": .5, "roof": .4}}.get(s, 1.0))
    MEL.set_material_instance_scalar_parameter_value(inst, "TexA", float(ASPECT.get(s, 1.0)))
    for pn, k_ in (("TexSU", 0), ("TexSV", 1)):
        MEL.set_material_instance_scalar_parameter_value(inst, pn, float(SHIFT.get(s, (1, 1))[k_]))
    MEL.update_material_instance(inst)
    EAL.save_loaded_asset(inst)
    mats[s] = inst
mats["glass"] = simple("M_HeroGlass", 0.06, 0.8, col=(0.012, 0.015, 0.018), two=True)
mats["tubelight"] = simple("M_HeroTube", 0.4, emissive=float(os.environ.get("JINNISTAN_TUBE", 4000)), col=(1, 1, 1))
mats["wire"] = simple("M_HeroWire", 0.7)
mats["ceramic"] = simple("M_HeroGloss", 0.3)
mats["plastic"] = mats["ceramic"]
mats["leather"] = simple("M_HeroLeather", 0.5)
mats["bulb"] = simple("M_HeroBulb", 0.4, emissive=1500.0, col=(1, .8, .5), glow=(1.0, .58, .22))
mats["rubber"] = simple("M_HeroRubber", 0.82, 0.3)
mats["rim"] = simple("M_HeroRim", 0.32, 0.9)
mats["lamp"] = simple("M_HeroLamp", 0.12, 0.7)
mats["plate"] = mats["ceramic"]
mats["rim"] = simple("M_HeroRim", 0.36, 0.9, metal=0.85)
mats["foliage"] = cutout("M_HeroLeaf", tex("leaf.png", "c"), True)
mats["decal"] = cutout("M_HeroDecal", tex("decals.png", "c"), False)
mats["goods"] = simple("M_HeroGoods", 0.7, texture=goods)
mats["signs"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Signs")
mats["conoc"] = tinted("M_HeroConoc", tex("conoc.png", "c"))
mats["bougain"] = tinted("M_HeroBougain", tex("bougain.png", "c"))
mats["glow"] = simple("M_HeroGlow", 0.4, emissive=float(os.environ.get("JINNISTAN_GLOW", 40)), glow=(1.0, .9, .75))
mats["poster"] = simple("M_HeroPoster", 0.45, texture=tex("poster3_c.jpg", "c"))
mats["led"] = simple("M_HeroLED", 0.25, texture=EAL.load_asset(f"{TEX}/T_Hero_poster3_c"), emissive_tex=float(os.environ.get("JINNISTAN_LED", 6)))
mats["solar"] = simple("M_HeroSolar", 0.12, 0.8, col=(0.015, 0.022, 0.05))
if (TSRC / "petrol_c.jpg").exists():                          # petrol station brand atlas (fictional brands), softly backlit
    mats["petrol"] = simple("M_HeroPetrol", 0.35, texture=tex("petrol_c.jpg", "c"), emissive_tex=float(os.environ.get("JINNISTAN_PETROL_GLOW", 0.8)))
mats["bark"] = EAL.load_asset("/Game/Jinnistan/Hero/nature/Materials/M_Bark")
log("materials built")

old = {s: EAL.load_asset(f"{iw.GAME_ROOT}/Materials/Instances/MI_{s.capitalize()}") for s in ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
old["roof"] = old["trim"] = old["concrete"]
old["metal"] = old["lamp"] = old["prop"]
old["facade"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Facade")
old["signs"] = mats["signs"]
mats["lawn"] = old["grass"]
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def bring(path, dest, table, nanite):
    if EAL.does_directory_exist(f"{dest}/{path.stem}"):
        EAL.delete_directory(f"{dest}/{path.stem}")
    mesh = iw.import_mesh(path, dest, path.stem)
    if not mesh:
        unreal.log_error(f"[hero-import] failed {path}")
        return
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name")).lower()
        if slot in table:
            mesh.set_material(i, table[slot])
        elif "signs" in path.stem.lower():
            mesh.set_material(i, mats["signs"])
        else:
            unreal.log_warning(f"[hero-import] {path.stem}: no material for {slot}")
    iw.complex_collision(mesh)
    ns = mesh.get_editor_property("nanite_settings")
    if nanite or ns.get_editor_property("enabled"):
        ns.set_editor_property("enabled", nanite)
        ns.set_editor_property("target_minimum_residency_in_kb", 0 if path.stem.startswith("FH_") else int(os.environ.get("JINNISTAN_RESIDENCY", 16384)))   # fully resident: no spiky half-streamed shapes (keep small for big districts)
        sub.set_nanite_settings(mesh, ns, apply_changes=True)
    EAL.save_loaded_asset(mesh)
    return mesh


files = sorted(SRC.glob("*.glb"))
only = os.environ.get("JINNISTAN_ONLY")
for k, f in enumerate(files):
    if os.environ.get("JINNISTAN_STRIP") != "1" and (not only or any(f.stem.startswith(o) for o in only.split(","))):
        bring(f, DEST, mats, "Proxy" not in f.stem and "Tree" not in f.stem)
    if k % 20 == 0:
        log(f"{k}/{len(files)}")
for f in sorted((SRC / "strip").glob("*.glb")):
    if not only:
        bring(f, f"{DEST}/Strip", old, False)      # no Nanite on cut chunks: small meshes, exact shapes
EAL.save_directory(ROOT, only_if_is_dirty=True, recursive=True)
log("ALL DONE")
