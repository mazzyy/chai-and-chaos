"""Swap the city's ball trees / paper grass / bushes for the new ones in the open level. No save here."""
import unreal
EAL = unreal.EditorAssetLibrary; N = "/Game/Jinnistan/Hero/nature"
def log(m): unreal.log(f"[nature-place] {m}")
def place(load_all=False):
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem); WPL = unreal.WorldPartitionBlueprintLibrary
    trees = [EAL.load_asset(f"{N}/Plants/NT_Tree{k}_Unit/StaticMeshes/NT_Tree{k}_Unit") for k in "ABC"]; bush = EAL.load_asset(f"{N}/Plants/NT_Bush/StaticMeshes/NT_Bush"); tall = EAL.load_asset(f"{N}/Grass/NT_GrassTall/StaticMeshes/NT_GrassTall"); full = [EAL.load_asset(f"{N}/Plants/NT_Tree{k}/StaticMeshes/NT_Tree{k}") for k in "ABC"]
    assert all(trees) and bush and tall and all(full)
    if load_all:
        r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
        WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(("Props_", "Hero_tree"))])
    c_ = {"Trees": 0, "Bushes": 0, "Grass": 0, "Palms": 0}; hero = 0
    for a in eas.get_all_level_actors():
        l = a.get_actor_label()
        if l.startswith("Hero_tree"):
            sc = a.get_component_by_class(unreal.StaticMeshComponent); a.modify(); sc.modify(); k = sum(map(ord, l)) % 3
            sc.set_editor_property("static_mesh", full[k]); s = .75 + (sum(map(ord, l)) % 5) * .06; a.set_actor_scale3d(unreal.Vector(s, s, s)); hero += 1
        if not l.startswith("Props_"): continue
        for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            n = c.get_name(); k = next((q for q in c_ if n.startswith(q)), None)
            if not k: continue
            a.modify(); c.modify(); c_[k] += c.get_instance_count()
            if k == "Trees": c.set_editor_property("static_mesh", trees[sum(map(ord, l)) % 3]); c.set_cull_distances(49000, 70000)
            elif k == "Palms": c.set_editor_property("static_mesh", EAL.load_asset(f"{N}/Plants/NT_Palm/StaticMeshes/NT_Palm"))
            elif k == "Bushes": c.set_editor_property("static_mesh", bush); c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION); c.set_cull_distances(12000, 18000)
            elif k == "Grass": c.set_editor_property("static_mesh", tall); c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION); c.set_cull_distances(5000, 7500)
            c.set_editor_property("affect_distance_field_lighting", False)
            for i in range(c.get_num_materials()): c.set_material(i, None) if False else None
    log(f"{c_} hero trees {hero}")
