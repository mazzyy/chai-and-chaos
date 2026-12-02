import unreal
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    if a.get_actor_label().startswith("TOWER_"):
        c=a.get_component_by_class(unreal.StaticMeshComponent); m=c.static_mesh
        unreal.log(f"[tv] {a.get_actor_label()} mesh={m.get_path_name() if m else None} tris={m.get_num_triangles(0) if m else 0} mat={c.get_material(0).get_name() if m else None}")
