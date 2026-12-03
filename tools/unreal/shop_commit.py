"""Place the real 3D shop props (layout.json 'shops', from tools/hero/shop_props.py) into L_KarachiCity and SAVE.
One StaticMeshActor per prop, labelled SHOP_<street>_<n>; earlier ones are removed first, so it can run again.
Meshes: /Game/Jinnistan/Hero/props/sp_* (prop_import.py). Run headless: JINNISTAN_STREETS=burns_road,flyovers_mazar,..."""
import json
import os

import unreal

REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
STREETS = os.environ.get("JINNISTAN_STREETS", "burns_road,flyovers_clifton,flyovers_mazar,flyovers_airport").split(",")
EAL = unreal.EditorAssetLibrary
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SAVE = os.environ.get("JINNISTAN_SAVE") == "1"


def log(m):
    unreal.log(f"[shop-commit] {m}")


unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
meshes, total = {}, 0
for st in STREETS:
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    shops = L.get("shops", [])
    tag = f"SHOP_{st}_"
    # load what stands around the shops (and every earlier shop prop of this street, wherever it is)
    if shops:
        xs = [i["e"] for i in shops]; ys = [i["s"] for i in shops]
        b = unreal.Box(unreal.Vector((min(xs) - 50) * 100, (min(ys) - 50) * 100, -500000), unreal.Vector((max(xs) + 50) * 100, (max(ys) + 50) * 100, 500000))
        r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
        WPL.load_actors([d.get_editor_property("guid") for d in r])
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(tag)])
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith(tag)]
    for a in old:
        eas.destroy_actor(a)
    n = 0
    for i, it in enumerate(shops):
        stem = os.path.basename(it["glb"]).split(".")[0]          # prop_import keeps the hyphens (sp-tea-stall-a)
        if stem not in meshes:
            meshes[stem] = EAL.load_asset(f"/Game/Jinnistan/Hero/props/{stem}/StaticMeshes/{stem}")
            if not meshes[stem]:
                unreal.log_warning(f"[shop-commit] missing mesh {stem}")
        mesh = meshes[stem]
        if not mesh:
            continue
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(it["e"] * 100, it["s"] * 100, it["y"] * 100))
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=it["yaw"]), False)
        a.set_actor_scale3d(unreal.Vector(it["scale"], it["scale"], it["scale"]))
        a.set_actor_label(f"{tag}{i:04d}_{stem}")
        a.set_folder_path(f"Jinnistan/Hero/{st}/Shops")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_editor_property("affect_distance_field_lighting", False)
        c.set_editor_property("ld_max_draw_distance", 9000.0)      # shop insides: not drawn beyond 90 m
        c.set_editor_property("cast_dynamic_shadow", True)
        n += 1
    total += n
    log(f"{st}: removed {len(old)} old, placed {n} of {len(shops)}")
if SAVE:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_all_dirty_levels()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"SAVED {total}")
else:
    log(f"placed {total} (not saved)")
