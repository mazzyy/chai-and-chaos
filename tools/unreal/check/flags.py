import unreal
EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
for p in EAL.list_assets("/Game/Jinnistan/Hero/Materials", recursive=False):
    m = EAL.load_asset(p)
    if isinstance(m, unreal.Material):
        m.set_editor_property("used_with_nanite", True); m.set_editor_property("used_with_instanced_static_meshes", True); MEL.recompile_material(m); EAL.save_loaded_asset(m, False); unreal.log(f"[flags] {m.get_name()} {m.get_editor_property('used_with_nanite')}")
for p in EAL.list_assets("/Game/Jinnistan/Hero/Materials", recursive=False):
    m = EAL.load_asset(p)
    if isinstance(m, unreal.MaterialInstanceConstant): MEL.update_material_instance(m); EAL.save_loaded_asset(m, False)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if isinstance(a, unreal.DirectionalLight):
        c = a.get_component_by_class(unreal.DirectionalLightComponent); a.modify(); c.modify(); c.set_editor_property("cast_cloud_shadows", False); unreal.log("[flags] sun cloud shadows off")
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True); unreal.log("[flags] DONE")
