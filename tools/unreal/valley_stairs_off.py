"""Remove the valley's wooden stairs (they read as a railway in the 4 Dec check render) and save.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/valley_stairs_off.py" valley_stairs_off"""
import unreal
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("Valley_VK_stairs")])
fog = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Valley_VK_stairs")]
for a in fog:
    eas.destroy_actor(a)
if fog:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log(f"[valley-stairs] removed {len(fog)} stair pieces, SAVED")
unreal.log("[valley-stairs] ALL DONE")
