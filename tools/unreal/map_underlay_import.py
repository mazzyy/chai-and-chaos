"""Import the zoomed-out map picture (assets/staging/map/T_MapUnderlay.png, tools/hero/map_underlay.py) for the game's
3D map (AJinnistanPlayerController::UpdateMapUnderlay). Everything goes under /Game/Jinnistan/Materials/Map, which is
always cooked (the game loads it by path):
  T_MapUnderlay   the picture, never streamed (a plane kilometres across would otherwise get its lowest mip)
  M_MapUnderlay   unlit; UV from the world position, so the picture lands on the right streets on any plane
  SM_MapPlane     copy of the engine's 1 m plane
Headless: tools/unreal/check/headless.sh /tmp/jinnistan_check/map_underlay_import.py map_underlay_import"""
import json
import os

import unreal

REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
D = "/Game/Jinnistan/Materials/Map"
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
meta = json.load(open(f"{REPO}/assets/staging/map/T_MapUnderlay.json"))


def log(m):
    unreal.log(f"[map-underlay] {m}")


t = unreal.AssetImportTask()
t.filename = f"{REPO}/assets/staging/map/T_MapUnderlay.png"
t.destination_path = D
t.destination_name = "T_MapUnderlay"
t.replace_existing = True
t.automated = True
t.save = True
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
tex = EAL.load_asset(f"{D}/T_MapUnderlay")
if not tex:
    raise RuntimeError("texture import failed")
tex.set_editor_property("never_stream", True)
tex.set_editor_property("srgb", True)
tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
tex.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
tex.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
EAL.save_loaded_asset(tex)
log(f"texture {tex.blueprint_get_size_x()} px")

if EAL.does_asset_exist(f"{D}/M_MapUnderlay"):
    EAL.delete_asset(f"{D}/M_MapUnderlay")
m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_MapUnderlay", D, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -900, 0)
mask = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -700, 0)
mask.set_editor_property("r", True); mask.set_editor_property("g", True)
mask.set_editor_property("b", False); mask.set_editor_property("a", False)
org = MEL.create_material_expression(m, unreal.MaterialExpressionConstant2Vector, -700, 150)
org.set_editor_property("r", meta["east0"] * 100.0); org.set_editor_property("g", meta["south0"] * 100.0)
sub = MEL.create_material_expression(m, unreal.MaterialExpressionSubtract, -500, 0)
size = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 150)
size.set_editor_property("r", meta["size_m"] * 100.0)
div = MEL.create_material_expression(m, unreal.MaterialExpressionDivide, -350, 0)
smp = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSample, -200, 0)
smp.set_editor_property("texture", tex)
MEL.connect_material_expressions(wp, "", mask, "")
MEL.connect_material_expressions(mask, "", sub, "A")
MEL.connect_material_expressions(org, "", sub, "B")
MEL.connect_material_expressions(sub, "", div, "A")
MEL.connect_material_expressions(size, "", div, "B")
MEL.connect_material_expressions(div, "", smp, "UVs")
MEL.connect_material_property(smp, "RGB", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
MEL.recompile_material(m)
EAL.save_loaded_asset(m)
log("material built")

if not EAL.does_asset_exist(f"{D}/SM_MapPlane"):
    EAL.duplicate_asset("/Engine/BasicShapes/Plane", f"{D}/SM_MapPlane")
pl = EAL.load_asset(f"{D}/SM_MapPlane")
if not pl:
    raise RuntimeError("plane copy failed")
EAL.save_loaded_asset(pl)
log(f"plane bounds {pl.get_bounds().box_extent}")
log("ALL DONE")
