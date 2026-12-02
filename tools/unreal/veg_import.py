"""Import the dressed Unreal sample trees (build/hero/vegetation/TR_*.glb, made by tools/blender/tree_dress.py) as Nanite
static meshes under /Game/Jinnistan/Hero/vegetation. The leaves are real leaf geometry, so they use an opaque two-sided
material (no opacity mask). New assets only; touches no level.   Run with tools/unreal/check/headless.sh."""
import os
import sys
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
R = "/Game/Jinnistan/Hero/vegetation"
TEX = REPO / "assets/staging/hero/tex"
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def tex(f, normal=False):
    n = "T_Veg_" + Path(f).stem
    iw.import_file(TEX / f, R + "/Textures", n)
    t = EAL.load_asset(f"{R}/Textures/{n}")
    if normal:
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    EAL.save_loaded_asset(t)
    return t


def mat(name, t, tint, rough, two, normal=None):
    m = iw.new_material(name, R + "/Materials")
    m.set_editor_property("used_with_nanite", True)
    m.set_editor_property("two_sided", two)
    s = iw.expr(m, unreal.MaterialExpressionTextureSample, -700, 0, texture=t)
    k = iw.expr(m, unreal.MaterialExpressionConstant3Vector, -700, 250, constant=unreal.LinearColor(*tint, 1))
    mu = iw.expr(m, unreal.MaterialExpressionMultiply, -400, 0)
    MEL.connect_material_expressions(s, "RGB", mu, "A"); MEL.connect_material_expressions(k, "", mu, "B")
    MEL.connect_material_property(mu, "", MP.MP_BASE_COLOR)
    MEL.connect_material_property(iw.expr(m, unreal.MaterialExpressionConstant, -400, 300, r=rough), "", MP.MP_ROUGHNESS)
    if normal:
        n = iw.expr(m, unreal.MaterialExpressionTextureSample, -700, 450, texture=normal, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_property(n, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(m); EAL.save_loaded_asset(m)
    return m


bark = mat("M_VegBark", tex("pve_bark_c.png"), (1, 1, 1), .9, False, tex("pve_bark_n.png", True))
twig = mat("M_VegTwig", tex("pve_twig_c.png"), (1, 1, 1), .9, False)
leaf_t = tex("pve_leaf.png")
leaves = {"TR_Neem_A": mat("M_VegLeafNeemA", leaf_t, (.58, .74, .42), .75, True), "TR_Neem_B": mat("M_VegLeafNeemB", leaf_t, (.66, .80, .46), .75, True)}
for f in sorted((REPO / "build/hero/vegetation").glob("TR_*.glb")):
    if EAL.does_directory_exist(f"{R}/{f.stem}"):
        EAL.delete_directory(f"{R}/{f.stem}")
    sm = iw.import_mesh(f, R, f.stem)
    if not sm:
        unreal.log_error(f"[veg] failed {f}")
        continue
    for i, s in enumerate(sm.get_editor_property("static_materials")):
        slot = str(s.get_editor_property("material_slot_name")).lower()
        sm.set_material(i, leaves.get(f.stem, leaves["TR_Neem_A"]) if "foliage" in slot else bark if slot in ("bark_pve", "mi_pve_tree_01_bark") else twig)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    sub.set_nanite_settings(sm, ns, apply_changes=True)
    body = sm.get_editor_property("body_setup")                 # collision: trunk only (a capsule), walk through leaves
    try:
        sub.remove_collisions(sm)
        sub.add_simple_collisions(sm, unreal.ScriptingCollisionShapeType.CAPSULE)
    except Exception as e:
        unreal.log_warning(f"[veg] collision {e}")
    EAL.save_loaded_asset(sm)
    unreal.log(f"[veg] {f.stem} ok")
EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
unreal.log("[veg] ALL DONE")
