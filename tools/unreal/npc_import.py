"""Import the prepared NPCs (tools/character/npc_prep.py -> build/npc/prep) as NEW assets; touches no level.
  /Game/Jinnistan/NPC/Materials   M_NPC (opaque) and M_NPC_Hair (alpha-tested, two-sided), skeletal + Nanite-free
  /Game/Jinnistan/NPC/<id>/       SK_<id> (own skeleton, 4 LODs), MI_<id>_body / _hair, IK_<id>, RTG_<id>,
                                  A_<id>_Idle, A_<id>_Walk (the project's Manny idle and walk, retargeted)
  tools/unreal/check/headless.sh "$PWD/tools/unreal/npc_import.py" npc_import      (NPC_ONLY=<id,id>)"""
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
EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
AT = unreal.AssetToolsHelpers.get_asset_tools()
SKS = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
R = "/Game/Jinnistan/NPC"
PREP = REPO / "build" / "npc" / "prep"
IDS = json.loads((REPO / "tools" / "character" / "npc_ids.json").read_text())
MANNY = "/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"
ANIMS = {"Idle": "/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle", "Walk": "/Game/Characters/Mannequins/Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd"}
errors = []


def log(m):
    unreal.log(f"[npc-import] {m}")


def master(name, masked):
    path = f"{R}/Materials/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    m = AT.create_asset(name, f"{R}/Materials", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    if masked:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("two_sided", True)
        m.set_editor_property("opacity_mask_clip_value", 0.4)
    t = MEL.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -500, 0)
    t.set_editor_property("parameter_name", "Tex")
    MEL.connect_material_property(t, "RGB", MP.MP_BASE_COLOR)
    if masked:
        MEL.connect_material_property(t, "A", MP.MP_OPACITY_MASK)
    r = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 250)
    r.set_editor_property("r", .62 if not masked else .5)
    MEL.connect_material_property(r, "", MP.MP_ROUGHNESS)
    s = MEL.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 330)
    s.set_editor_property("r", .35)
    MEL.connect_material_property(s, "", MP.MP_SPECULAR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def texture(png, dest, name):
    iw.import_file(png, dest, name)
    t = EAL.load_asset(f"{dest}/{name}")
    t.set_editor_property("max_texture_size", 2048)
    t.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_CHARACTER)
    EAL.save_loaded_asset(t)
    return t


def import_mesh(fbx, dest, name):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    sd = ui.get_editor_property("skeletal_mesh_import_data")
    sd.set_editor_property("import_morph_targets", False)
    sd.set_editor_property("convert_scene", True)
    task = unreal.AssetImportTask()
    for k, v in (("filename", str(fbx)), ("destination_path", dest), ("destination_name", name), ("automated", True),
                 ("replace_existing", True), ("save", False), ("options", ui)):
        task.set_editor_property(k, v)
    AT.import_asset_tasks([task])
    for p in EAL.list_assets(dest, recursive=False):
        a = EAL.load_asset(p.split(".")[0])
        if isinstance(a, unreal.SkeletalMesh):
            return a
    return None


def rig_for(mesh, dest, name):
    path = f"{dest}/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    rig = AT.create_asset(name, dest, unreal.IKRigDefinition, unreal.IKRigDefinitionFactory())
    c = unreal.IKRigController.get_controller(rig)
    c.set_skeletal_mesh(mesh)
    c.apply_auto_generated_retarget_definition()
    try:
        c.apply_auto_fbik()
    except Exception as e:
        log(f"{name}: no auto FBIK ({e})")
    EAL.save_loaded_asset(rig)
    return rig, c


def retargeter(src_rig, dst_rig, dest, name):
    path = f"{dest}/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    rtg = AT.create_asset(name, dest, unreal.IKRetargeter, unreal.IKRetargetFactory())
    c = unreal.IKRetargeterController.get_controller(rtg)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.SOURCE, src_rig)
    c.set_ik_rig(unreal.RetargetSourceOrTarget.TARGET, dst_rig)
    for step, fn in (("default ops", lambda: c.add_default_ops()),
                     ("ops rig", lambda: c.assign_ik_rig_to_all_ops(unreal.RetargetSourceOrTarget.TARGET, dst_rig)),
                     ("ops setup", lambda: c.run_op_initial_setup(0)),
                     ("align", lambda: c.auto_align_all_bones(unreal.RetargetSourceOrTarget.TARGET, unreal.RetargetAutoAlignMethod.CHAIN_TO_CHAIN))):
        try:
            fn()
        except Exception as e:
            log(f"{name}: {step} skipped ({e})")
    try:
        for i in range(c.get_num_retarget_ops()):
            log(f"{name}: op {i} {c.get_op_name(i)}")
    except Exception:
        pass
    EAL.save_loaded_asset(rtg)
    return rtg


def lods(mesh):
    try:
        SKS.regenerate_lod(mesh, 4, True, False)
    except Exception as e:
        errors.append(f"lod {mesh.get_name()}: {e}")
        return []
    return [SKS.get_num_verts(mesh, i) for i in range(SKS.get_lod_count(mesh))]


def main():
    unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX false")
    only = [x for x in os.environ.get("NPC_ONLY", "").split(",") if x]
    mats = {"body": master("M_NPC", False), "hair": master("M_NPC_Hair", True)}
    manny = EAL.load_asset(MANNY)
    src_rig, _ = rig_for(manny, f"{R}/Rigs", "IK_NPC_Manny")
    anims = {k: EAL.load_asset(v) for k, v in ANIMS.items()}
    done = {}
    for long, nid in IDS.items():
        if only and nid not in only:
            continue
        d = PREP / long
        dest = f"{R}/{nid}"
        if EAL.does_directory_exist(dest):
            EAL.delete_directory(dest)
        mesh = import_mesh(d / f"{long}.fbx", dest, f"SK_{nid}")
        if mesh is None:
            errors.append(f"{nid}: mesh not imported"); continue
        for i, sm in enumerate(mesh.get_editor_property("materials")):
            slot = str(sm.get_editor_property("material_slot_name")).lower()
            k = "hair" if slot.endswith("_hair") else "body"
            png = d / f"T_{long}_{k}.png"
            if not png.exists():
                continue
            mi = AT.create_asset(f"MI_{nid}_{k}", dest, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
            MEL.set_material_instance_parent(mi, mats[k])
            MEL.set_material_instance_texture_parameter_value(mi, "Tex", texture(png, dest, f"T_{nid}_{k}"))
            EAL.save_loaded_asset(mi)
            sm.set_editor_property("material_interface", mi)
            ms = list(mesh.get_editor_property("materials")); ms[i] = sm; mesh.set_editor_property("materials", ms)
        verts = lods(mesh)
        EAL.save_loaded_asset(mesh)
        rig, _ = rig_for(mesh, dest, f"IK_{nid}")
        rtg = retargeter(src_rig, rig, dest, f"RTG_{nid}")
        made = {}
        fn = unreal.IKRetargetBatchOperation.duplicate_and_retarget
        if not done:
            log("retarget call: " + (fn.__doc__ or "").replace("\n", " ")[:600])
        ad = [EAL.find_asset_data(v) for v in ANIMS.values()]
        out = None
        for args in ((ad, manny, mesh, rtg, "", "", f"A_{nid}_", "", dest, False, False),
                     (ad, manny, mesh, rtg, "", "", f"A_{nid}_", "", dest, False),
                     (ad, manny, mesh, rtg, "", "", f"A_{nid}_", "", dest)):
            try:
                out = fn(*args); break
            except Exception as e:
                last = e
        if out is None:
            errors.append(f"{nid}: retarget failed {last}"); out = []
        for a in out or []:
            p = (str(a.package_name) if hasattr(a, "package_name") else a.get_path_name()).split(".")[0]
            kind = "Idle" if "Idle" in p else "Walk"
            want = f"{dest}/A_{nid}_{kind}"
            if p != want:
                EAL.rename_asset(p, want)
            made[kind] = want
        done[nid] = dict(lod_verts=verts, anims=sorted(made), slots=[str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("materials")])
        log(f"{nid}: lods {verts}, anims {sorted(made)}")
        unreal.SystemLibrary.collect_garbage()
    EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
    (REPO / "build" / "npc" / "import.json").write_text(json.dumps(done, indent=1))
    log(f"ALL DONE, {len(done)} characters, {len(errors)} errors" + (": " + " | ".join(errors[:10]) if errors else ""))


main()
