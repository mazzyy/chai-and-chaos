"""M_Facade v2 for the map buildings: the sharper atlas (tools/hero/facade_atlas_v2.py, 512 px cells) and ROOMS BEHIND
THE WINDOWS. Every glass pixel looks into a box room (walls, tiled floor, ceiling with a tube light, a sofa or bed,
cupboard / door / calendar on the back wall, curtains) worked out per pixel from the view ray (interior mapping), so
the windows read as see-through with real depth instead of flat black glass. Rooms vary per window; some are lit at
night. Shop and tower glass keep more of their photo. Rebuilds /Game/Jinnistan/Materials/M_Facade IN PLACE (every map
chunk keeps pointing at it). Headless: tools/unreal/check/headless.sh facade_v2.py   (JINNISTAN_SAVE is not needed:
only assets change, not the level)."""
import json
import os
import sys
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

EAL, MEL = iw.EAL, iw.MEL
TEXP = REPO / "assets/staging/hero/tex/T_FacadeAtlas2.png"
META = json.loads((REPO / "assets/staging/hero/tex/T_FacadeAtlas2.json").read_text())

# view ray in "window cell" units: x along the bay (0..1), y up the storey (0..1), z into the room (negative),
# built from screen derivatives of the camera-relative position and UV0, so it needs no tangents
ROOM = """
float3 dp1 = ddx(WP), dp2 = ddy(WP);                       // derivatives first: never inside a branch
float2 du1 = ddx(UV0), du2 = ddy(UV0);
float3 room = float3(0, 0, 0);
float tube = 0.0, lightIn = 0.0, dz = 0.0;
bool shopGlass = (ii == 5);
bool towerGlass = (ii == 3);
[branch] if (glass > 0.5 && !shopGlass) {
float det = du1.x * du2.y - du2.x * du1.y;
det = abs(det) > 1e-12 ? det : 1e-12;
float3 T = (dp1 * du2.y - dp2 * du1.y) / det;
float3 Bv = (dp2 * du1.x - dp1 * du2.x) / det;
float3 N = normalize(cross(T, Bv) + float3(0, 0, 1e-6));
float3 dv = normalize(WP);
if (dot(N, dv) > 0.0) N = -N;
float lt = max(length(T), 1.0);
float3 rd = float3(dot(dv, T) / max(dot(T, T), 1.0), dot(dv, Bv) / max(dot(Bv, Bv), 1.0), dot(dv, N) / lt);
rd.z = min(rd.z, -0.02);
rd.x = abs(rd.x) < 1e-4 ? 1e-4 : rd.x;  rd.y = abs(rd.y) < 1e-4 ? 1e-4 : rd.y;
float3 ro = float3(f.x, 1.0 - f.y, 0.0);
float dep = 0.85;
float rid = JIN_HASH(cell * 2.7 + seed * 31.0);
float k = JIN_HASH(cell + 41.0 + seed);
float k2 = JIN_HASH(cell * 1.9 + 9.0 + seed);
float3 pal[6] = {float3(0.86, 0.82, 0.70), float3(0.66, 0.80, 0.74), float3(0.74, 0.82, 0.90), float3(0.90, 0.76, 0.72), float3(0.93, 0.92, 0.88), float3(0.84, 0.86, 0.66)};
float3 wc = pal[(int)min(5.0, floor(rid * 6.0))];
float tx = (rd.x > 0.0 ? 1.0 - ro.x : ro.x) / abs(rd.x);
float ty = (rd.y > 0.0 ? 1.0 - ro.y : ro.y) / abs(rd.y);
float tz = dep / abs(rd.z);
float tt = min(tx, min(ty, tz));
float3 hp = ro + rd * tt;
dz = saturate(-hp.z / dep);
if (tt == tz) {                                            // back wall: cupboard, door or calendar
    room = wc * 0.92;
    if (k > 0.55 && hp.x > 0.10 && hp.x < 0.40 && hp.y < 0.74) room = float3(0.32, 0.21, 0.13) * (0.9 + 0.1 * step(0.5, frac(hp.x * 12.0)));
    else if (k < 0.25 && abs(hp.x - 0.62) < 0.07 && abs(hp.y - 0.62) < 0.08) room = float3(0.80, 0.28, 0.22);
    if (k2 > 0.78 && hp.x > 0.58 && hp.x < 0.86 && hp.y < 0.76) room = float3(0.44, 0.31, 0.21);
} else if (tt == ty) {
    if (rd.y < 0.0) {                                       // floor: terrazzo / tiles
        float ch = fmod(floor(hp.x * 6.0) + floor(dz * 5.0), 2.0);
        room = lerp(float3(0.40, 0.38, 0.35), float3(0.54, 0.52, 0.48), ch * (0.4 + 0.6 * step(0.5, k)));
    } else {                                                // ceiling with a tube light and a fan
        room = float3(0.86, 0.86, 0.84);
        if (abs(hp.x - 0.5) < 0.2 && abs(dz - 0.75) < 0.02) { room = float3(1.0, 1.0, 1.0); tube = 1.0; }
        if (length(float2(hp.x - 0.5, dz - 0.45)) < 0.035) room = float3(0.2, 0.2, 0.2);
    }
} else {                                                    // side walls
    room = wc * 0.78;
}
// sofa / bed / table against the back wall
float3 bmin = float3(0.14 + 0.2 * k2, 0.0, -dep), bmax = float3(0.66 + 0.2 * k2, 0.18 + 0.12 * k, -dep + 0.26 + 0.12 * k);
float3 t0 = (bmin - ro) / rd, t1 = (bmax - ro) / rd;
float3 tmn = min(t0, t1), tmx = max(t0, t1);
float tn = max(max(tmn.x, tmn.y), tmn.z), tf = min(min(tmx.x, tmx.y), tmx.z);
if (rid > 0.25 && tn < tf && tn > 0.0 && tn < tt) {
    float3 sofa[4] = {float3(0.45, 0.20, 0.16), float3(0.24, 0.30, 0.42), float3(0.55, 0.50, 0.42), float3(0.30, 0.36, 0.26)};
    room = sofa[(int)min(3.0, floor(k * 4.0))] * (tn == tmn.y ? 1.0 : 0.75);
    dz = saturate(-(ro.z + rd.z * tn) / dep); tube = 0.0;
}
lightIn = lerp(0.42, 0.16, dz);                             // daylight falls off into the room
// curtains just behind the glass: none, one side, both sides, or a sheer net
float cs = JIN_HASH(cell + 77.0 + seed * 5.0);
float cw = 0.16 + 0.22 * JIN_HASH(cell + 78.0 + seed);
float3 cpal[4] = {float3(0.62, 0.18, 0.16), float3(0.80, 0.72, 0.52), float3(0.26, 0.40, 0.52), float3(0.48, 0.52, 0.30)};
float3 cc = cpal[(int)min(3.0, floor(JIN_HASH(cell + 79.0) * 4.0))] * (0.78 + 0.22 * sin(ro.x * 70.0));
bool cur = (cs > 0.30 && ro.x < cw) || (cs > 0.62 && ro.x > 1.0 - cw);
if (cur) { room = cc; lightIn = 0.5; tube = 0.0; dz = 0.0; }
else if (cs > 0.9) { room = lerp(room, float3(0.92, 0.92, 0.88), 0.6); lightIn = max(lightIn, 0.4); }
}
"""


def material(atlas_tex):
    m = META
    fams = sorted(m["families"].values(), key=lambda f: f["index"])
    head = (iw.FACADE_HEAD.replace("BASES", ", ".join(f"{f['base']:.1f}" for f in fams))
            .replace("COUNTS", ", ".join(f"{f['count']:.1f}" for f in fams))
            .replace("PERROW", f"{m['perRow']:.1f}").replace("CELL", f"{m['cell']:.1f}")
            .replace("PAD", f"{m['pad']:.1f}").replace("INNER", f"{m['cell'] - 2 * m['pad']:.1f}")
            .replace("SIZE", f"{m['size']:.1f}"))
    mat = iw.new_material("M_Facade")
    E = iw.expr
    uv0 = E(mat, unreal.MaterialExpressionTextureCoordinate, -900, -200, coordinate_index=0)
    uv1 = E(mat, unreal.MaterialExpressionTextureCoordinate, -900, -50, coordinate_index=1)
    vc = E(mat, unreal.MaterialExpressionVertexColor, -900, 100)
    atlas = E(mat, unreal.MaterialExpressionTextureObjectParameter, -900, 250, parameter_name="Atlas", texture=atlas_tex)
    night = iw.night_param(mat, -900, 400)
    strength = E(mat, unreal.MaterialExpressionScalarParameter, -900, 500, parameter_name="EmissiveStrength", default_value=20.0)
    bump = E(mat, unreal.MaterialExpressionScalarParameter, -900, 560, parameter_name="ReliefStrength", default_value=8.5)
    wp = E(mat, unreal.MaterialExpressionWorldPosition, -900, 650)
    try:                                                       # camera-relative: small numbers, exact derivatives
        wp.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE_WORLD_POSITION)
    except Exception as e:
        unreal.log_warning(f"[facade-v2] camera-relative position: {e}")
    F3, F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    ins = ["UV0", "UV1", "VC", "Atlas", "Night", "Strength", "Bump", "WP"]
    base = iw.custom(mat, -400, -200, head + ROOM + """
float3 g3 = shopGlass ? t.rgb : (towerGlass ? lerp(room * lightIn, t.rgb * 0.55, 0.55) : lerp(room * lightIn, t.rgb * 0.5, 0.12));
return (t.rgb * (wall * VC.rgb + detail + sgn * sc)) * grimeAO + glass * g3;""", ins, F3, "Facade colour + rooms")
    rough = iw.custom(mat, -400, 50, head + "return lerp(0.82, (ii == 3) ? 0.05 : 0.14, glass);", ins, F1, "Facade roughness")
    norm = iw.custom(mat, -400, 430, head + """
float2 off = g * 0.02;
float mc = m;
float mrx = Atlas.SampleGrad(AtlasSampler, auv + float2(off.x, 0.0), ddx(UV0) * g, ddy(UV0) * g).a;
float mry = Atlas.SampleGrad(AtlasSampler, auv + float2(0.0, off.y), ddx(UV0) * g, ddy(UV0) * g).a;
float hc = (mc > 0.83) ? -1.0 : (mc > 0.17 ? 0.6 : 0.0);
float hx = (mrx > 0.83) ? -1.0 : (mrx > 0.17 ? 0.6 : 0.0);
float hy = (mry > 0.83) ? -1.0 : (mry > 0.17 ? 0.6 : 0.0);
float2 slope = float2(hx - hc, hy - hc) * Bump;
return normalize(float3(-slope.x, slope.y, 1.0));""", ins, F3, "Facade relief normal")
    emis = iw.custom(mat, -400, 250, head + ROOM + """
float lit = step(0.62, JIN_HASH(cell * 1.37 + seed * 17.0)) * (0.5 + 0.5 * JIN_HASH(cell + 2.3));
float3 warm = lerp(float3(1.0, 0.78, 0.52), float3(0.85, 0.93, 1.0), step(0.7, JIN_HASH(cell + 5.0)));
float3 inside = shopGlass ? t.rgb * 1.4 : room * warm * (0.55 + 0.45 * (1.0 - dz)) + tube * 3.0;
return Night * Strength * (glass * lit * inside * (ground ? 1.6 : 1.0) + sgn * sc * (ground ? 1.2 : 0.0))
     + glass * tube * (1.0 - Night) * 0.6;""", ins, F3, "Facade night rooms")
    for c in (base, rough, emis, norm):
        for src, pin in ((uv0, "UV0"), (uv1, "UV1"), (vc, "VC"), (atlas, "Atlas"), (night, "Night"), (strength, "Strength"), (bump, "Bump"), (wp, "WP")):
            MEL.connect_material_expressions(src, "", c, pin)
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(emis, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    return mat


objs = iw.import_file(TEXP, f"{iw.GAME_ROOT}/Textures", "T_FacadeAtlas2")
tex = next((o for o in objs if isinstance(o, unreal.Texture2D)), None) or EAL.load_asset(f"{iw.GAME_ROOT}/Textures/T_FacadeAtlas2")
tex.set_editor_property("srgb", True)
EAL.save_loaded_asset(tex)
mat = material(tex)
EAL.save_loaded_asset(mat)
unreal.log("[facade-v2] M_Facade rebuilt: 512 px atlas + rooms behind the windows. ALL DONE")
