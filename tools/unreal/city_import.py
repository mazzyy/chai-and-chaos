"""Import the 3D city facades as NEW assets (touches no level, changes no existing mesh):
  /Game/Jinnistan/City/Materials   M_CitySkin (wall plaster, colour per building from per-instance data, world-aligned so
                                   neighbouring units join without seams) + MI_City_skin, MI_City_skinstone
  /Game/Jinnistan/City/Units       the facade units (build/city/modules)
  /Game/Jinnistan/City/Chunks      copies of map chunks with the old wall cut away behind shops (build/city/chunks)
Also sets the instancing usage flag on M_HeroDecal (needed by instanced decals in a packaged game).
Run headless: tools/unreal/check/headless.sh tools/unreal/city_import.py      (env JINNISTAN_CITY_ONLY=units|chunks)"""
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
CITY = f"{iw.GAME_ROOT}/City"
HERO = f"{iw.GAME_ROOT}/Hero"
UNITS, CHUNKS = REPO / "build" / "city" / "modules", REPO / "build" / "city" / "chunks"
ONLY = os.environ.get("JINNISTAN_CITY_ONLY", "")
errors = []


def log(m):
    unreal.log(f"[city-import] {m}")


def err(m):
    errors.append(m)
    unreal.log_error(f"[city-import] {m}")


HEAD = """
float3 p = WP * 0.01;                                        // metres: x east, y south, z up
float2 tt = normalize(float2(-N.y, N.x) + float2(1e-4, 0));
float2 UVW = (abs(N.z) > 0.7) ? p.xy : float2(dot(p.xy, tt), -p.z);
float SEED = frac(dot(Tint, float3(12.9898, 78.233, 37.719)) * 43.7);
float HZ = p.z;
#define HH(q) frac(sin(dot(q, float2(127.1, 311.7))) * 43758.5453)
float2 hcell = float2(UVW.x * 2.6 + SEED * 91.0, UVW.y * 0.16);
float2 i0 = floor(hcell), f0 = frac(hcell); f0 = f0 * f0 * (3 - 2 * f0);
float streak = lerp(lerp(HH(i0), HH(i0 + float2(1, 0)), f0.x), lerp(HH(i0 + float2(0, 1)), HH(i0 + float2(1, 1)), f0.x), f0.y);
float2 bc = UVW * 0.45 + SEED * 57.0; float2 bi = floor(bc), bf = frac(bc); bf = bf * bf * (3 - 2 * bf);
float big = lerp(lerp(HH(bi), HH(bi + float2(1, 0)), bf.x), lerp(HH(bi + float2(0, 1)), HH(bi + float2(1, 1)), bf.x), bf.y);
float side = 1 - saturate(abs(N.z) * 2.0);
float damp = saturate(1 - (HZ - 0.25) / 1.25) * (0.45 + 0.55 * big) * side;
float run = smoothstep(0.55, 1.0, streak) * (0.4 + 0.6 * big) * side * saturate(HZ / 3.0);
float dirt = saturate((damp * 0.55 + run * 0.42) * DirtK);
"""


def skin_master():
    mat = iw.new_material("M_CitySkin", f"{CITY}/Materials")
    for k in ("used_with_nanite", "used_with_instanced_static_meshes"):
        mat.set_editor_property(k, True)
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    C = MEL.connect_material_expressions
    F1, F2, F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2, unreal.CustomMaterialOutputType.CMOT_FLOAT3
    wp = X(unreal.MaterialExpressionWorldPosition, -1700, 0)
    nn = X(unreal.MaterialExpressionVertexNormalWS, -1700, 150)
    tint = X(unreal.MaterialExpressionPerInstanceCustomData3Vector, -1700, 300)
    for k, v in (("data_index", 0),):
        try:
            tint.set_editor_property(k, v)
        except Exception as e:
            err(f"PerInstanceCustomData3Vector.{k}: {e}")
    tile = X(unreal.MaterialExpressionScalarParameter, -1700, 450, parameter_name="TileMetres", default_value=4.0)
    dk = X(unreal.MaterialExpressionScalarParameter, -1700, 550, parameter_name="DirtK", default_value=0.8)
    use = X(unreal.MaterialExpressionScalarParameter, -1700, 650, parameter_name="UseTint", default_value=1.0)
    mpc = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/MPC_Weather")
    wet = X(unreal.MaterialExpressionCollectionParameter, -1700, 750, collection=mpc, parameter_name="Wetness")
    uv = iw.custom(mat, -1350, 0, HEAD + "return UVW / Tile;", ["WP", "N", "Tint", "Tile", "DirtK"], F2, "world-aligned wall UV")
    for s_, p_ in ((wp, "WP"), (nn, "N"), (tint, "Tint"), (tile, "Tile"), (dk, "DirtK")):
        C(s_, "", uv, p_)
    T = {k: EAL.load_asset(f"{HERO}/Textures/T_Hero_plaster_{k}") for k in ("c", "n", "m")}
    tc = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, -300, parameter_name="C", texture=T["c"])
    tn = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 0, parameter_name="N", texture=T["n"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tm = X(unreal.MaterialExpressionTextureSampleParameter2D, -1000, 300, parameter_name="M", texture=T["m"], sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    for t in (tc, tn, tm):
        C(uv, "", t, "UVs")
    ins = ["WP", "N", "Tint", "Tile", "DirtK", "Use", "TC", "TM", "Wet"]
    base = iw.custom(mat, -500, -200, HEAD + """
float3 tn_ = lerp(float3(1, 1, 1), Tint, Use);
float3 c = TC * lerp(float3(1, 1, 1), tn_, TM.g);
c *= lerp(0.86, 1.06, big);
float3 grime = c * float3(0.40, 0.36, 0.31) + float3(0.012, 0.010, 0.008);
c = lerp(c, grime, dirt);
c = lerp(c, lerp(c, float3(0.30, 0.27, 0.23), 0.5), saturate(N.z) * 0.22 * big);   // settled dust on ledges
return c * lerp(1.0, 0.6, Wet);""", ins, F3, "City wall colour")
    rough = iw.custom(mat, -500, 200, HEAD + "return lerp(saturate(TM.r + dirt * 0.1), 0.28, Wet * 0.7);", ins, F1, "City wall roughness")
    ao = iw.custom(mat, -500, 400, HEAD + "return saturate(1 - TM.b * 0.45);", ins, F1, "City wall AO")
    for c in (base, rough, ao):
        for s_, so, p_ in ((wp, "", "WP"), (nn, "", "N"), (tint, "", "Tint"), (tile, "", "Tile"), (dk, "", "DirtK"), (use, "", "Use"),
                           (tc, "RGB", "TC"), (tm, "RGB", "TM"), (wet, "", "Wet")):
            C(s_, so, c, p_)
    MEL.connect_material_property(base, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(ao, "", MP.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(tn, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def skin_instance(name, parent, tex, tile, dirt, use_tint):
    path = f"{CITY}/Materials/{name}"
    inst = EAL.load_asset(path) if EAL.does_asset_exist(path) else iw.ASSET_TOOLS.create_asset(name, f"{CITY}/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(inst, parent)
    for k in ("c", "n", "m"):
        MEL.set_material_instance_texture_parameter_value(inst, k.upper(), EAL.load_asset(f"{HERO}/Textures/T_Hero_{tex}_{k}"))
    for k, v in (("TileMetres", tile), ("DirtK", dirt), ("UseTint", use_tint)):
        MEL.set_material_instance_scalar_parameter_value(inst, k, float(v))
    MEL.update_material_instance(inst)
    EAL.save_loaded_asset(inst)
    return inst


def unit_materials():
    m = {s: EAL.load_asset(f"{HERO}/Materials/MI_Hero_{s}") for s in
         ("plaster", "plasterold", "stone", "concrete", "metal", "wood", "fabric", "louvre", "shutter", "shutterp", "slabs", "bamboo")}
    for k, n in (("glass", "M_HeroGlass"), ("tubelight", "M_HeroTube"), ("decal", "M_HeroDecal"), ("goods", "M_HeroGoods"), ("wire", "M_HeroWire")):
        m[k] = EAL.load_asset(f"{HERO}/Materials/{n}")
    dec = m["decal"]
    if dec and not dec.get_editor_property("used_with_instanced_static_meshes"):
        dec.set_editor_property("used_with_instanced_static_meshes", True)
        MEL.recompile_material(dec)
        EAL.save_loaded_asset(dec)
        log("M_HeroDecal: instancing flag set")
    sk = skin_master()
    m["skin"] = skin_instance("MI_City_skin", sk, "plaster", 4.0, 0.8, 1.0)
    m["skinstone"] = skin_instance("MI_City_skinstone", sk, "stone", 2.4, 0.5, 0.0)
    missing = [k for k, v in m.items() if not v]
    if missing:
        raise RuntimeError(f"missing materials {missing}")
    return m


def chunk_materials():
    M = f"{iw.GAME_ROOT}/Materials"
    m = {s: EAL.load_asset(f"{M}/Instances/MI_{s.capitalize()}") for s in
         ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
    m["roof"] = m["trim"] = m["concrete"]
    m["metal"] = m["lamp"] = m["prop"]
    m["facade"] = EAL.load_asset(f"{M}/M_Facade")
    missing = [k for k, v in m.items() if not v]
    if missing:
        raise RuntimeError(f"missing chunk materials {missing}")
    return m


sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def bring(path, dest, table, nanite=True):
    if EAL.does_directory_exist(f"{dest}/{path.stem}"):
        EAL.delete_directory(f"{dest}/{path.stem}")
    mesh = iw.import_mesh(path, f"{dest}/{path.stem}", path.stem)
    if not mesh:
        err(f"not imported: {path.name}")
        return None
    bad = []
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name")).lower()
        mat = table.get(slot)
        if mat is None:
            bad.append(slot)
        else:
            mesh.set_material(i, mat)
    if bad:
        err(f"{path.stem}: no material for slots {bad}")
    iw.complex_collision(mesh)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    EAL.save_loaded_asset(mesh)
    return mesh


def main():
    cat = json.loads((UNITS / "modules.json").read_text())["units"]
    if ONLY != "chunks":
        mats = unit_materials()
        log("materials ready: " + ", ".join(sorted(mats)))
        n, tris = 0, 0
        for k, name in enumerate(sorted(cat)):
            mesh = bring(UNITS / f"{name}.glb", f"{CITY}/Units", mats)
            if mesh:
                n += 1
                tris += mesh.get_num_triangles(0)
                want = set(cat[name]["mats"])
                got = {str(s.get_editor_property("material_slot_name")).lower() for s in mesh.get_editor_property("static_materials")}
                if want != got:
                    err(f"{name}: slots {sorted(got)} != {sorted(want)}")
            if k % 40 == 0:
                log(f"units {k}/{len(cat)}")
                unreal.SystemLibrary.collect_garbage()
        log(f"UNITS {n}/{len(cat)} imported, {tris:,} triangles")
    if ONLY != "units":
        cm = chunk_materials()
        files = sorted(CHUNKS.glob("*.glb"))
        n = 0
        for k, f in enumerate(files):
            if bring(f, f"{CITY}/Chunks", cm):
                n += 1
            if k % 20 == 0:
                log(f"chunks {k}/{len(files)}")
                EAL.save_directory(f"{CITY}/Chunks", only_if_is_dirty=True, recursive=True)
                unreal.SystemLibrary.collect_garbage()
        log(f"CHUNKS {n}/{len(files)} imported")
    EAL.save_directory(CITY, only_if_is_dirty=True, recursive=True)
    log(f"ALL DONE, {len(errors)} errors" + (": " + " | ".join(errors[:10]) if errors else ""))


main()
