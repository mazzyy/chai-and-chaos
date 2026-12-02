"""Place the hero flyover groups (and their rebuilt front-row houses) into L_KarachiCity and SAVE.
Run headless after the owner approved: JINNISTAN_GROUPS=clifton,mazar,airport"""
import json, os, sys
import unreal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
WPL = unreal.WorldPartitionBlueprintLibrary
import importlib, district_place
for g in os.environ.get("JINNISTAN_GROUPS", "clifton,mazar,airport").split(","):
    st = f"flyovers_{g}"
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    xs = [p[0] for c in L["corridors"] for p in c]; ys = [p[1] for c in L["corridors"] for p in c]
    b = unreal.Box(unreal.Vector((min(xs) - 300) * 100, (min(ys) - 300) * 100, -500000), unreal.Vector((max(xs) + 300) * 100, (max(ys) + 300) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
    os.environ["JINNISTAN_STREET"] = st
    importlib.reload(district_place)
    district_place.place()
    unreal.log(f"[fly-commit] placed {st}")
# hero streets already in the level: drop the floating balconies / ACs / doors of the map buildings they replaced
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for st in os.environ.get("JINNISTAN_PROP_CLEAN", "burns_road,towers").split(","):
    if not st:
        continue
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    if not L.get("originals"):
        continue
    xs = [q[0] for p_ in L["originals"] for q in p_]; ys = [q[1] for p_ in L["originals"] for q in p_]
    b = unreal.Box(unreal.Vector((min(xs) - 60) * 100, (min(ys) - 60) * 100, -500000), unreal.Vector((max(xs) + 60) * 100, (max(ys) + 60) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    n = district_place.clear_props(actors, [], district_place.Outlines(L["originals"]), (min(xs) - 5, min(ys) - 5, max(xs) + 5, max(ys) + 5))
    unreal.log(f"[fly-commit] {st}: removed {n} floating map props")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_all_dirty_levels()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log("[fly-commit] SAVED")
