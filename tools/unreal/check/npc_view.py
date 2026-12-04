"""Editor check of the NPC meshes: puts four characters on Burns Road (ref pose, idle, walk) and renders them
with city_tour.py's camera rig. Saves nothing.  JR_CAMS=build/npc/view_cams.json tools/city/ue_check.sh npc_view.py npc_view"""
import unreal
src = open("/tmp/jinnistan_check/city_tour.py").read()
hook = 'wa = [a for a in eas.get_all_level_actors() if a.get_class().get_name() == "JinnistanWeather"]'
spawn = '''
EALx = unreal.EditorAssetLibrary
for k, (nid, anim, t) in enumerate((("Hoodie", None, 0), ("Hoodie", "Walk", .3), ("ImranB", "Idle", .5), ("Saree", "Walk", .6), ("Carry", "Idle", .2))):
    m = EALx.load_asset(f"/Game/Jinnistan/NPC/{nid}/SK_{nid}")
    a = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(-291192 + (k - 2) * 120, -152346 - 600, 8), unreal.Rotator(0, 0, 90))
    c = a.get_component_by_class(unreal.SkeletalMeshComponent)
    c.set_skeletal_mesh_asset(m)
    if anim:
        an = EALx.load_asset(f"/Game/Jinnistan/NPC/{nid}/A_{nid}_{anim}")
        c.set_update_animation_in_editor(True)
        c.override_animation_data(an, True, False, t, 0.0)
    log(f"npc {nid} {anim} mesh {m is not None}")
'''
assert src.count(hook) == 1
exec(src.replace(hook, spawn + hook))
