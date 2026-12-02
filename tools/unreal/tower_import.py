"""Import the user's towers with a sharpening material (glass mask, floor lines, mullions, lit windows at night),
plus the map chunks with the plots cut out (build/hero/towers/strip)."""
import math
import os
import sys
from pathlib import Path

import unreal

REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build/unreal")
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools/unreal"))
import import_world as iw  # noqa: E402

iw.FORCE_REIMPORT = True
EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
R = "/Game/Jinnistan/Hero/towers"
MATS = R + "/Materials"
F3, F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1


def log(m):
    unreal.log(f"[tower] {m}")


HEAD = """
float3 n = normalize(N); float ca = cos(Yaw), sa = sin(Yaw);
float2 nl = float2(n.x * ca + n.y * sa, -n.x * sa + n.y * ca);
float2 pl = float2(WP.x * ca + WP.y * sa, -WP.x * sa + WP.y * ca) / 100;
float u = abs(nl.x) > abs(nl.y) ? pl.y : pl.x; float v = WP.z / 100; float wall = saturate((0.75 - abs(n.z)) * 4);
float lum = dot(T, float3(.3, .59, .11)); float blue = saturate((T.b - T.r) * 9 + 0.05); float dark = saturate((0.16 - lum) * 9);
float glass = saturate(max(blue, dark)) * wall * saturate((v - 5) / 3) * step(T.g, T.b * 1.12 + 0.02);
float fw = max(fwidth(v), 1e-4), fu = max(fwidth(u), 1e-4);
float fl = abs(frac(v / FloorH) - 0.5) * FloorH; float slab = 1 - smoothstep(0.16, 0.16 + fw * 1.5, FloorH * 0.5 - fl);
float mu = abs(frac(u / 1.5) - 0.5) * 1.5; float mull = 1 - smoothstep(0.035, 0.035 + fu * 1.5, 0.75 - mu);
float fadeL = saturate(1.2 - fw * 2.0), fadeM = saturate(1.1 - fu * 3.0);
float2 cell = floor(float2(u / 1.5, v / FloorH)); float h = frac(sin(dot(cell, float2(12.9898, 78.233))) * 43758.5453);
"""


def tower_mat(name, tex, yaw, floor, glass):
    m = iw.new_material(name, MATS)
    m.set_editor_property("used_with_nanite", True)
    X = lambda c, x, y, **k: iw.expr(m, c, x, y, **k)
    t = X(unreal.MaterialExpressionTextureSample, -1200, 0, texture=tex)
    wp = X(unreal.MaterialExpressionWorldPosition, -1200, 250)
    nn = X(unreal.MaterialExpressionVertexNormalWS, -1200, 400)
    ya = X(unreal.MaterialExpressionConstant, -1200, 550, r=yaw)
    fh = X(unreal.MaterialExpressionConstant, -1200, 620, r=floor)
    gl = X(unreal.MaterialExpressionConstant3Vector, -1200, 700, constant=unreal.LinearColor(*glass, 1))
    night = iw.night_param(m, -1200, 850)
    ins = ["T", "WP", "N", "Yaw", "FloorH", "G", "Night"]
    # the textures are now painted from real elevations: keep their colours and floors, only add glass reflection + night lights
    base = iw.custom(m, -500, 0, HEAD + "float3 c = saturate((T - 0.5) * 1.06 + 0.5); return lerp(c, c * 0.8, glass * 0.3);", ins, F3, "tower colour")
    rough = iw.custom(m, -500, 200, HEAD + "return lerp(0.82, 0.12 + 0.1 * h, glass);", ins, F1, "tower roughness")
    emis = iw.custom(m, -500, 400, HEAD + "return Night * glass * step(0.66, h) * (1 - max(slab, mull)) * lerp(float3(1, .72, .42), float3(.85, .92, 1), step(.85, h)) * 12;",
                     ins, F3, "night windows")
    for c in (base, rough, emis):
        for s, p, i in ((t, "RGB", "T"), (wp, "", "WP"), (nn, "", "N"), (ya, "", "Yaw"), (fh, "", "FloorH"), (gl, "", "G"), (night, "", "Night")):
            MEL.connect_material_expressions(s, p, c, i)
    for s, p in ((base, MP.MP_BASE_COLOR), (rough, MP.MP_ROUGHNESS), (emis, MP.MP_EMISSIVE_COLOR)):
        MEL.connect_material_property(s, "", p)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m, False)
    return m


sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for n, yaw, fl, g in (("TW_Icon", -45.9, 4.0, (.05, .10, .12)), ("TW_Emaar", 30, 3.3, (.07, .10, .12)), ("TW_Parsa", 60, 3.3, (.06, .12, .18))):
    if EAL.does_directory_exist(f"{R}/{n}"):
        EAL.delete_directory(f"{R}/{n}")
    sm = iw.import_mesh(REPO / f"build/hero/towers/{n}.glb", R, n)
    tx = [EAL.load_asset(p) for p in EAL.list_assets(f"{R}/{n}/Textures", recursive=True)]
    tx = [t for t in tx if isinstance(t, unreal.Texture2D)]
    col = next((t for t in tx if t.get_editor_property("srgb")), tx[0])
    M = tower_mat("M_" + n, col, math.radians(yaw), fl, g)
    for i in range(len(sm.static_materials)):
        sm.set_material(i, M)
    iw.complex_collision(sm)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    ns.set_editor_property("target_minimum_residency_in_kb", 2048)
    sub.set_nanite_settings(sm, ns, apply_changes=True)
    EAL.save_loaded_asset(sm, False)
    log(f"{n} tris {sm.get_num_triangles(0)} tex {[(t.get_name(), t.get_editor_property('srgb')) for t in tx]}")

old = {s: EAL.load_asset(f"{iw.GAME_ROOT}/Materials/Instances/MI_{s.capitalize()}") for s in
       ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
old["roof"] = old["trim"] = old["concrete"]
old["metal"] = old["lamp"] = old["prop"]
old["facade"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Facade")
old["surf"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Surf")
old["water"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Water")
signs = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/M_Signs")
for f in sorted((REPO / "build/hero/towers/strip").glob("*.glb")):
    if EAL.does_directory_exist(f"{R}/Strip/{f.stem}"):
        EAL.delete_directory(f"{R}/Strip/{f.stem}")
    sm = iw.import_mesh(f, R + "/Strip", f.stem)
    for i, x in enumerate(sm.static_materials):
        s = str(x.get_editor_property("material_slot_name")).lower()
        mat = signs if "Signs" in f.stem else old.get(s)
        if mat:
            sm.set_material(i, mat)
        else:
            log(f"no material for slot {s} in {f.stem}")
    iw.complex_collision(sm)
    EAL.save_loaded_asset(sm, False)
    log(f"strip {f.stem}")
EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
log("ALL DONE")
