"""Save a hero street and the city lighting fix into L_KarachiCity (headless, after user approval)."""
import json, os, sys
import unreal
sys.dont_write_bytecode = True
REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
sys.path.insert(0, REPO + "/tools/unreal")
os.environ["JINNISTAN_SAVE"] = "1"
import hero_place
def log(m): unreal.log(f"[hero-commit] {m}")
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
descs = [d for d in r if str(d.get_editor_property("label")).startswith(("SM_Chunk", "SetPiece_", "Landmark_", "Hero_"))]
log(f"{len(r)} actors, {len(descs)} to fix")
n = 0
for i in range(0, len(descs), 60):
    g = [d.get_editor_property("guid") for d in descs[i:i + 60]]
    labels = {str(d.get_editor_property("label")) for d in descs[i:i + 60]}
    WPL.load_actors(g)
    for a in eas.get_all_level_actors():
        if a.get_actor_label() in labels:
            for c in a.get_components_by_class(unreal.StaticMeshComponent):
                if c.get_editor_property("affect_distance_field_lighting"):
                    a.modify(); c.modify()
                    c.set_editor_property("affect_distance_field_lighting", False)
                    n += 1
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    WPL.unload_actors(g)
log(f"lighting fix on {n} components")
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for nm in ("SM_EmpressMarket", "SM_Saddar1"):
    m = unreal.load_asset(f"/Game/Jinnistan/World/SetPieces/{nm}/StaticMeshes/{nm}")
    if m:
        ns = m.get_editor_property("nanite_settings"); ns.set_editor_property("target_minimum_residency_in_kb", 16384)
        sub.set_nanite_settings(m, ns, apply_changes=True); unreal.EditorAssetLibrary.save_loaded_asset(m); log(f"{nm} fully resident")
    else: log(f"{nm} not found")
L = json.load(open(f"{REPO}/build/hero/{hero_place.STREET}/layout.json"))
xs = [p[0] for p in L["corridor"]]; ys = [p[1] for p in L["corridor"]]
# whole 800 m prop cells + 400 m chunks that overlap the street
b = unreal.Box(unreal.Vector((min(xs) - 900) * 100, (min(ys) - 900) * 100, -500000), unreal.Vector((max(xs) + 900) * 100, (max(ys) + 900) * 100, 500000))
q = WPL.get_intersecting_actor_descs(b); q = q[1] if isinstance(q, tuple) else q
WPL.load_actors([d.get_editor_property("guid") for d in q]); log(f"loaded {len(q)} around the street")
hero_place.place(); hero_place.look()
unreal.EditorAssetLibrary.save_asset("/Game/Jinnistan/Materials/Instances/MI_Paving", only_if_is_dirty=False)
unreal.EditorAssetLibrary.save_asset("/Game/Jinnistan/Materials/Instances/MI_Grass", only_if_is_dirty=False)
hero_place.save()
import nature_place
nature_place.place(load_all=True)
import tower_place, json as _j
for t in _j.load(open(REPO + "/build/hero/towers/layout.json"))["towers"]:
    q = WPL.get_intersecting_actor_descs(unreal.Box(unreal.Vector((t["e"] - 500) * 100, (t["s"] - 500) * 100, -500000), unreal.Vector((t["e"] + 500) * 100, (t["s"] + 500) * 100, 500000))); q = q[1] if isinstance(q, tuple) else q; WPL.load_actors([d.get_editor_property("guid") for d in q])
tower_place.place()
hero_place.save()
log("ALL DONE")
