"""Remove the valley's local fog volumes (far too dense in the 4 Dec check render) and save; the city's height fog
gives the haze. tools/unreal/check/headless.sh "$PWD/tools/unreal/valley_fog_off.py" valley_fog_off"""
import unreal
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("Valley_Fog")])
fog = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Valley_Fog")]
for a in fog:
    eas.destroy_actor(a)
if fog:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log(f"[valley-fog] removed {len(fog)} fog volumes, SAVED")
unreal.log("[valley-fog] ALL DONE")
