"""Log where each petrol station actor is and how big it is (no save): PS_xx label, location, bounds, mesh triangles, materials."""
import json, os
import unreal
REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
WPL = unreal.WorldPartitionBlueprintLibrary
L = json.load(open(f"{REPO}/build/hero/petrol/layout.json"))
for c in L["corridors"]:
    xs = [p[0] for p in c]; ys = [p[1] for p in c]
    b = unreal.Box(unreal.Vector((min(xs) - 60) * 100, (min(ys) - 60) * 100, -500000), unreal.Vector((max(xs) + 60) * 100, (max(ys) + 60) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    lab = a.get_actor_label()
    if "PS_" not in lab and "petrol" not in lab.lower():
        continue
    o, e = a.get_actor_bounds(False)
    sm = a.static_mesh_component.static_mesh if isinstance(a, unreal.StaticMeshActor) else None
    mats = [m.get_name() if m else None for m in a.static_mesh_component.get_materials()] if sm else []
    unreal.log(f"[petrol-diag] {lab} loc={a.get_actor_location()} scale={a.get_actor_scale3d()} rot={a.get_actor_rotation()} "
               f"centre={o} extent={e} hidden={a.is_hidden_ed()} mesh={sm.get_name() if sm else None} "
               f"nanite={sm.get_editor_property('nanite_settings').enabled if sm else None} mats={mats}")
for i, s in enumerate(L.get("stations", [])):
    unreal.log(f"[petrol-diag] layout station {i}: {json.dumps(s)[:300]}")
unreal.log("[petrol-diag] DONE")
