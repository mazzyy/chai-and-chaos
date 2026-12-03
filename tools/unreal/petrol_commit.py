"""Place the petrol stations (build/hero/petrol, tools/hero/petrol_station.py) into L_KarachiCity and SAVE.
Loads a small box round each station (they are spread over the city), swaps the stripped chunks, places the meshes."""
import json, os, sys, importlib
import unreal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
WPL = unreal.WorldPartitionBlueprintLibrary
import district_place
L = json.load(open(f"{REPO}/build/hero/petrol/layout.json"))
for c in L["corridors"]:
    xs = [p[0] for p in c]; ys = [p[1] for p in c]
    b = unreal.Box(unreal.Vector((min(xs) - 120) * 100, (min(ys) - 120) * 100, -500000), unreal.Vector((max(xs) + 120) * 100, (max(ys) + 120) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
sp = f"{REPO}/build/hero/petrol/strip/strip.json"
if os.path.exists(sp):
    names = {s_["name"] for s_ in json.load(open(sp))}
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")) in names])
os.environ["JINNISTAN_STREET"] = "petrol"
importlib.reload(district_place)
district_place.place()
if os.environ.get("JINNISTAN_SAVE") == "1":
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_all_dirty_levels()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    unreal.log("[petrol-commit] SAVED")
else:
    unreal.log("[petrol-commit] placed (not saved)")
