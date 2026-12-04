"""The path railing's two rails and posts cast long shadows across the dirt path at low sun, which read as a railway
track in the 4 Dec renders. Turn its shadow off and save (valley_commit.py now does the same on a re-run).
  tools/unreal/check/headless.sh "$PWD/tools/unreal/valley_railing_shadow.py" valley_railing_shadow"""
import unreal
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("Valley_VK_railing")])
found = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Valley_VK_railing")]
for a in found:
    c = a.get_component_by_class(unreal.StaticMeshComponent)
    c.set_cast_shadow(False)
    a.modify()
if len(found) == 1:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[valley-railing] shadow off on 1 railing, SAVED")
else:
    unreal.log(f"[valley-railing] found {len(found)} railings, expected 1: nothing saved")
unreal.log("[valley-railing] ALL DONE")
