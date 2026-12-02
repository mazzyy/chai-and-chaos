"""Trees = own trunk + Epic scanned twigs (GeometryScript), grass clumps; trunk-only collision. New assets in /Game/Jinnistan/Hero/nature."""
import json, math, os, sys
from pathlib import Path
import unreal
REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan"); os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build/unreal"); sys.dont_write_bytecode = True; sys.path.insert(0, str(REPO / "tools/unreal"))
import import_world as iw
iw.FORCE_REIMPORT = True; EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
R = "/Game/Jinnistan/Hero/nature"; E = "/Game/Jinnistan/Hero/Epic"; MATS = R + "/Materials"; SRC = REPO / "build/hero/nature"
def log(m): unreal.log(f"[nature] {m}")
def tex(n):
    t = EAL.load_asset(f"{E}/{n}")
    for k, v in (("virtual_texture_streaming", False), ("max_texture_size", 2048 if "Leaf_C" in n else 1024)): t.set_editor_property(k, v)
    EAL.save_loaded_asset(t, False); return t
def mat(name, texture, masked, two, code, rough, vc=False, wind=0.0, tile=None):
    m = iw.new_material(name, MATS)
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", two)): m.set_editor_property(k, v)
    if masked: m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    if two: m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    if texture:
        s = iw.expr(m, unreal.MaterialExpressionTextureSample, -800, 0, texture=texture); pin = "RGB"
        if tile: MEL.connect_material_expressions(iw.expr(m, unreal.MaterialExpressionTextureCoordinate, -1000, 0, coordinate_index=0, u_tiling=tile[0], v_tiling=tile[1]), "", s, "UVs")
    else: s, pin = iw.expr(m, unreal.MaterialExpressionVertexColor, -800, 0), ""
    pr = iw.expr(m, unreal.MaterialExpressionPerInstanceRandom, -800, 250); c = iw.custom(m, -400, 0, code, ["T", "R"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "colour")
    MEL.connect_material_expressions(s, pin, c, "T"); MEL.connect_material_expressions(pr, "", c, "R"); MEL.connect_material_property(c, "", MP.MP_BASE_COLOR)
    if masked: MEL.connect_material_property(s, "A", MP.MP_OPACITY_MASK)
    if two:
        sc = iw.custom(m, -200, 200, "return C * float3(0.9, 1.0, 0.45) * 0.55;", ["C"], unreal.CustomMaterialOutputType.CMOT_FLOAT3, "light through leaf"); MEL.connect_material_expressions(c, "", sc, "C"); MEL.connect_material_property(sc, "", MP.MP_SUBSURFACE_COLOR)
    if two:                                                       # keep the soft up / outward normals on both sides (two-sided flips them -> black)
        m.set_editor_property("tangent_space_normal", False)
        MEL.connect_material_property(iw.expr(m, unreal.MaterialExpressionVertexNormalWS, -400, 600), "", MP.MP_NORMAL)
    MEL.connect_material_property(iw.expr(m, unreal.MaterialExpressionConstant, -400, 400, r=rough), "", MP.MP_ROUGHNESS)
    MEL.connect_material_property(iw.expr(m, unreal.MaterialExpressionConstant, -400, 480, r=.25), "", MP.MP_SPECULAR)
    MEL.recompile_material(m); EAL.save_loaded_asset(m, False); return m
LEAFT = EAL.load_asset("/Game/Jinnistan/Hero/Textures/T_Hero_leaf")
M_leaf = mat("M_NeemLeaf", LEAFT, True, True, "float g = dot(T, float3(.3,.59,.11)); return lerp(g.xxx, T, 0.78) * lerp(0.95, 1.5, R);", .75)
iw.import_file(REPO / "assets/staging/hero/tex/bark_c.jpg", "/Game/Jinnistan/Hero/Textures", "T_Hero_bark_c"); EAL.save_asset("/Game/Jinnistan/Hero/Textures/T_Hero_bark_c", False)
M_bark = mat("M_Bark", EAL.load_asset("/Game/Jinnistan/Hero/Textures/T_Hero_bark_c"), False, False, "return T;", .92, tile=(1.0, 1.0))
M_blade = mat("M_Blade", None, False, True, "return T * lerp(0.85, 1.25, R);", .8)
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
def finish(mesh, nanite, capsule=None):
    b = mesh.get_editor_property("body_setup")
    if b:
        g = unreal.KAggregateGeom()
        if capsule: r_, h_ = capsule; s = unreal.KSphylElem(); s.set_editor_property("center", unreal.Vector(0, 0, h_ / 2)); s.set_editor_property("radius", r_); s.set_editor_property("length", max(.1, h_ - 2 * r_)); g.set_editor_property("sphyl_elems", [s])
        b.set_editor_property("agg_geom", g); b.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    ns = mesh.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", nanite); ns.set_editor_property("target_minimum_residency_in_kb", 2048)
    try: ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)
    except Exception: pass
    sub.set_nanite_settings(mesh, ns, apply_changes=True); EAL.save_loaded_asset(mesh, False); log(f"{mesh.get_name()} tris {mesh.get_num_triangles(0)} capsules {len(b.get_editor_property('agg_geom').get_editor_property('sphyl_elems'))} slots {[str(x.get_editor_property('material_slot_name')) for x in mesh.static_materials]}")
info = json.loads((SRC / "trees.json").read_text())
for n in [*info, "NT_Bush"]:
    d = f"{R}/Plants/{n}"
    if EAL.does_directory_exist(d): EAL.delete_directory(d)
    sm = iw.import_mesh(SRC / f"{n}.glb", R + "/Plants", n)
    for i_, x in enumerate(sm.static_materials): sm.set_material(i_, M_leaf if "foliage" in str(x.get_editor_property("material_slot_name")) else M_bark)
    t = info.get(n); finish(sm, True, (t["trunk_r"] * 100, t["trunk_h"] * 100) if t else None)
for n in ("NT_GrassLawn", "NT_GrassMix", "NT_GrassTall"):
    if EAL.does_directory_exist(f"{R}/Grass/{n}"): EAL.delete_directory(f"{R}/Grass/{n}")
    sm = iw.import_mesh(SRC / f"{n}.glb", R + "/Grass", n); sm.set_material(0, M_blade); finish(sm, False)
old = EAL.load_asset("/Game/Jinnistan/Props/SM_Palm/StaticMeshes/SM_Palm"); M_frond = next(x.get_editor_property("material_interface") for x in old.static_materials if "rond" in str(x.get_editor_property("material_slot_name")))
if EAL.does_directory_exist(f"{R}/Plants/NT_Palm"): EAL.delete_directory(f"{R}/Plants/NT_Palm")
sm = iw.import_mesh(SRC / "NT_Palm.glb", R + "/Plants", "NT_Palm")
for i_, x in enumerate(sm.static_materials): sm.set_material(i_, M_frond if "frond" in str(x.get_editor_property("material_slot_name")) else M_bark)
finish(sm, False, (2.4, 88.0))
iw.import_file(REPO / "assets/staging/hero/tex/drygrass_c.jpg", "/Game/Jinnistan/Hero/Textures", "T_Hero_drygrass_c"); EAL.save_asset("/Game/Jinnistan/Hero/Textures/T_Hero_drygrass_c", False)
EAL.save_directory(R, only_if_is_dirty=False, recursive=True)
log("PASS1 DONE")
