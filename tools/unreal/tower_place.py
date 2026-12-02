"""Put the towers in the open level: swap the cut chunks, remove trees / props on the plots, spawn the towers (always loaded).
No save here."""
import json

import unreal

import hero_place

REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"
EAL = unreal.EditorAssetLibrary
G = "/Game/Jinnistan/Hero/towers"


def log(m):
    unreal.log(f"[tower-place] {m}")


def place():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    L = json.load(open(REPO + "/build/hero/towers/layout.json"))
    S = json.load(open(REPO + "/build/hero/towers/strip/strip.json"))
    A = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    sw = rm = 0
    for s in S:
        m = EAL.load_asset(f"{G}/Strip/{s['name']}_towers/StaticMeshes/{s['name']}_towers")
        a = A.get(s["name"])
        if a and m:
            c = a.get_component_by_class(unreal.StaticMeshComponent)
            a.modify()
            c.modify()
            c.set_editor_property("static_mesh", m)
            sw += 1
        else:
            log(f"NOT SWAPPED {s['name']} actor={bool(a)} mesh={bool(m)}")
    polys = L["clear"] + L["originals"]
    bb = [(min(p[0] for p in q) - 3, min(p[1] for p in q) - 3, max(p[0] for p in q) + 3, max(p[1] for p in q) + 3) for q in polys]
    for lbl, a in A.items():
        if lbl.startswith("TOWER_"):
            eas.destroy_actor(a)
        elif lbl.startswith("Props_"):
            for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
                k = []
                for i in range(c.get_instance_count()):
                    t = c.get_instance_transform(i, True)
                    t = t[1] if isinstance(t, tuple) else t
                    x, y = t.translation.x / 100, t.translation.y / 100
                    if any(b[0] < x < b[2] and b[1] < y < b[3] and hero_place.near(q, x, y, 1.6) for q, b in zip(polys, bb)):
                        k.append(i)
                if k:
                    a.modify()
                    c.modify()
                    c.remove_instances(k)
                    rm += len(k)
    for t in L["towers"]:
        m = EAL.load_asset(f"{G}/{t['mesh']}/StaticMeshes/{t['mesh']}")
        a = eas.spawn_actor_from_object(m, unreal.Vector(t["e"] * 100, t["s"] * 100, 0))
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=t["yaw"]), False)
        a.set_actor_label("TOWER_" + t["mesh"])
        a.set_folder_path("Jinnistan/Towers")
        a.get_component_by_class(unreal.StaticMeshComponent).set_editor_property("affect_distance_field_lighting", False)
        hero_place_always_loaded(a)
    log(f"swapped {sw}/{len(S)} chunk meshes, removed {rm} instances, placed {len(L['towers'])} towers")


def hero_place_always_loaded(a):
    for fn in (lambda: a.set_is_spatially_loaded(False), lambda: a.set_editor_property("is_spatially_loaded", False)):
        try:
            fn()
            return
        except Exception:
            continue
