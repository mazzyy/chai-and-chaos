"""Import the approved shalwar kameez (garments t24) into the game project, on the hero's body skeleton, with
its cotton and button materials stored on the mesh (UJinnHeroLook puts it on the player at runtime).

    JC_PROJECT=~/UnrealBuild/Jinnistan/Jinnistan.uproject run_editor.sh tools/character/ue/import_outfit_game.py
"""
import json, os, time
import unreal

OUT = "/Volumes/CrucialSSD/ue_scratch/jc/out"
SRC = "/Volumes/CrucialSSD/ue_scratch/jc/outfit"
FBX = os.path.join(SRC, "SKM_Hero_ShalwarKameez.fbx")
FABRIC = os.path.join(SRC, "T_Hero_Cotton.png")
DEST = "/Game/Hero/Outfit"
BODY = "/Game/Hero/Unpacked/MH_Hero/Body/SKM_MH_Hero_BodyMesh"
rep = {"t0": time.time(), "log": []}


def log(msg, **kw):
    rep["log"].append(f"{time.time() - rep['t0']:.0f}s {msg}")
    rep.update(kw)
    unreal.log(f"[jc-outfit] {msg}")
    with open(os.path.join(OUT, "import_outfit_game.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)


def import_texture(png, name):
    t = unreal.AssetImportTask()
    t.filename = png; t.destination_path = DEST; t.destination_name = name
    t.automated = True; t.replace_existing = True; t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(f"{DEST}/{name}")


def make_material(name, tex=None, tiling=7.0, color=(0.85, 0.82, 0.74), rough=0.85):
    mel = unreal.MaterialEditingLibrary
    path = f"{DEST}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    if tex:
        tc = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
        tc.set_editor_property("u_tiling", tiling); tc.set_editor_property("v_tiling", tiling)
        ts = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
        ts.set_editor_property("texture", tex)
        mel.connect_material_expressions(tc, "", ts, "UVs")
        mel.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
        c.set_editor_property("constant", unreal.LinearColor(*color, 1.0))
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 250)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    return m


def main():
    body = unreal.load_asset(BODY)
    skel = body.get_editor_property("skeleton")
    log(f"body skeleton {skel.get_path_name()}")
    t = unreal.AssetImportTask()
    t.filename = FBX; t.destination_path = DEST; t.destination_name = "SKM_Hero_ShalwarKameez"
    t.automated = True; t.replace_existing = True; t.save = False
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("skeleton", skel)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    t.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    paths = list(t.imported_object_paths)
    mesh = next((m for m in (unreal.load_asset(p) for p in paths) if isinstance(m, unreal.SkeletalMesh)), None)
    if mesh is None:
        raise RuntimeError(f"outfit import gave {paths}")
    tex = import_texture(FABRIC, "T_Hero_Cotton")
    mats = [make_material("M_Hero_Cotton", tex), make_material("M_Hero_Button", None, color=(0.80, 0.77, 0.70), rough=0.35)]
    slots = list(mesh.get_editor_property("materials"))
    for i, s in enumerate(slots):
        s.set_editor_property("material_interface", mats[min(i, 1)])
    mesh.set_editor_property("materials", slots)
    log("imported", mesh=mesh.get_path_name(), paths=paths, slots=len(slots),
        skeleton=mesh.get_editor_property("skeleton").get_path_name())
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    files = sorted(os.listdir(os.path.expanduser("~/UnrealBuild/Jinnistan/Content/Hero/Outfit")))
    log("saved", files=files)


tick = {"n": 0, "h": None, "done": False}


def on_tick(dt):
    tick["n"] += 1
    if tick["done"] or tick["n"] < 60:
        return
    tick["done"] = True
    unreal.unregister_slate_post_tick_callback(tick["h"])
    try:
        main()
    except Exception as e:
        import traceback
        log(f"ERROR {e!r}", trace=traceback.format_exc())
    log("done")
    unreal.SystemLibrary.quit_editor()


tick["h"] = unreal.register_slate_post_tick_callback(on_tick)
