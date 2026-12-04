"""Put the forest valley into L_KarachiCity and save (tools/city/valley_*.py, assets from valley_import.py).
The valley lies 4 km north of the last road tiles: World Partition (400 m cells, 1.2 km loading range) streams it in
only when the player is there. Actors (all labelled Valley_*): terrain tiles, water, wooden kit, plants as instanced
components in 400 m cells (Valley_Plants_<cx>_<cz>), local fog volumes. Re-running replaces the previous valley.
Saves only if every count matches.  tools/unreal/check/headless.sh "$PWD/tools/unreal/valley_commit.py" valley_commit"""
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path
import unreal
sys.dont_write_bytecode = True
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import city_place as CP  # noqa: E402
EAL = unreal.EditorAssetLibrary
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
R = "/Game/Jinnistan/Valley"
V = REPO / "build" / "city" / "valley"
CELL = 400
PATHS = {"TR": "/Game/Jinnistan/Hero/vegetation/{n}/StaticMeshes/{n}", "NT": "/Game/Jinnistan/Hero/nature/Plants/{n}/StaticMeshes/{n}",
         "NG": "/Game/Jinnistan/Hero/nature/Grass/{n}/StaticMeshes/{n}", "VG": R + "/Meshes/{n}/{n}/StaticMeshes/{n}",
         "FR": "/Game/Jinnistan/City/Forest/Meshes/{n}/{n}/StaticMeshes/{n}"}
# mesh name prefix -> (cull start m, cull end m, shadow, collision)
CULL = [("TR_", 1500, 1900, True, True), ("NT_Tree", 1300, 1700, True, True), ("NT_Bush", 220, 300, True, False),
        ("NT_Grass", 70, 95, False, False), ("VG_grass", 55, 75, False, False), ("VG_fern", 110, 150, False, False),
        ("VG_flower", 60, 85, False, False), ("VG_bush", 260, 340, True, False), ("VG_rock", 900, 1200, True, True),
        ("VG_boulder", 700, 900, True, True), ("VG_stump", 250, 320, True, True), ("FR_log", 250, 320, True, True)]


def log(m):
    unreal.log(f"[valley-commit] {m}")


def main():
    M = json.loads((V / "valley.json").read_text())
    P = json.loads((V / "plants.json").read_text())["items"]
    CX, CZ = M["centre"]
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("Valley_")])
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Valley_")]
    for a in old:
        eas.destroy_actor(a)
    log(f"removed {len(old)} earlier valley actors")
    fr = CP.frame()
    def put(mesh_path, e, s, label, collide=True, shadow=True):
        m = EAL.load_asset(mesh_path)
        if m is None:
            raise RuntimeError(f"missing {mesh_path}")
        a = eas.spawn_actor_from_object(m, fr.vec(e, s, 0))
        a.set_actor_label(label); a.set_folder_path("Jinnistan/Valley")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_editor_property("affect_distance_field_lighting", False)
        if not collide:
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(shadow)
        return a
    nt = 0
    for t in M["tiles"]:
        put(f"{R}/Terrain/{t['name']}/{t['name']}/StaticMeshes/{t['name']}", t["east"], t["south"], f"Valley_{t['name']}")
        nt += 1
    for w in M["water"]:
        put(f"{R}/Water/{w['name']}/{w['name']}/StaticMeshes/{w['name']}", CX, CZ, f"Valley_{w['name']}", collide=False, shadow=False)
    kit = sorted(p.stem for p in (V / "kit").glob("VK_*.glb"))
    for k in kit:
        put(f"{R}/Kit/{k}/{k}/StaticMeshes/{k}", CX, CZ, f"Valley_{k}", shadow=k != "VK_railing")   # rail shadows on the path looked like a railway
    log(f"terrain {nt}, water {len(M['water'])}, kit {len(kit)}")
    looks = {k: EAL.load_asset(f"{R}/Materials/{n}") for k, n in (("pink", "M_VegLeafPink"), ("gold", "M_BladeGold"), ("lush_tr", "M_VegLeafLush"),
                                                                  ("lush_nt", "M_NeemLeafLush"), ("green", "M_BladeGreen"))}
    missing = [k for k, v in looks.items() if v is None]
    if missing:
        raise RuntimeError(f"variant materials missing {missing}: run valley_import.py with VALLEY_ONLY=kit")
    seen = set()
    blue = {Path(p).stem: EAL.load_asset(p.split(".")[0]) for p in EAL.list_assets(f"{R}/Materials", recursive=False) if p.split(".")[0].endswith("_blue")}
    by = defaultdict(lambda: defaultdict(list))
    for key, x, z, y, yaw, sc, look in P:
        e, s = CX + x, CZ + z
        by[(math.floor(e / CELL), math.floor(s / CELL))][(key, look)].append((e, s, y, yaw, sc))
    meshes, placed, comps = {}, 0, 0
    for (cx, cz), per in sorted(by.items()):
        h = eas.spawn_actor_from_class(unreal.StaticMeshActor, fr.vec((cx + .5) * CELL, (cz + .5) * CELL, 0))
        h.set_actor_label(f"Valley_Plants_{cx}_{cz}"); h.set_folder_path("Jinnistan/Valley")
        for (key, look), items in sorted(per.items()):
            st, name = key.split(":")
            path = PATHS[st].format(n=name)
            if path not in meshes:
                meshes[path] = EAL.load_asset(path)
                if not meshes[path]:
                    raise RuntimeError(f"plant mesh missing {path}")
            comp = CP.add_ism(h, meshes[path], f"{name}{look}")
            comp.add_instances([unreal.Transform(location=fr.vec(e, s, y), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=math.degrees(yaw)),
                                                 scale=unreal.Vector(sc, sc, sc)) for e, s, y, yaw, sc in items], False, True)
            if look:
                for i, slot in enumerate(meshes[path].get_editor_property("static_materials")):
                    sn = str(slot.get_editor_property("material_slot_name")).lower()
                    if look == "pink" and "foliage" in sn:
                        comp.set_material(i, looks["pink"])
                    elif look == "lush" and "foliage" in sn:
                        comp.set_material(i, looks["lush_tr" if st == "TR" else "lush_nt"])
                    elif look in ("gold", "green") and "blade" in sn:
                        comp.set_material(i, looks[look])
                    elif look == "blue":
                        mi = slot.get_editor_property("material_interface")
                        b = blue.get(f"{mi.get_name()}_blue") if mi else None
                        if b:
                            comp.set_material(i, b)
            if look and (name, look) not in seen:                          # proof the variant took
                seen.add((name, look))
                log(f"look {name}/{look}: " + ", ".join(f"{i}:{comp.get_material(i).get_name() if comp.get_material(i) else None}" for i in range(comp.get_num_materials())))
            c0, c1, shadow, collide = next(((a, b, c, d) for p_, a, b, c, d in CULL if name.startswith(p_)), (300, 400, True, False))
            comp.set_cull_distances(c0 * 100, c1 * 100)
            comp.set_cast_shadow(shadow)
            comp.set_editor_property("affect_distance_field_lighting", False)
            if not collide:
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            placed += comp.get_instance_count()
            comps += 1
    log(f"plants placed {placed:,} of {len(P):,} in {comps} components, {len(by)} cells")
    fog = 0
    try:
        if os.environ.get("VALLEY_FOG") != "1":                         # off: far too dense in the first check
            raise RuntimeError("off")
        for (x, z, rad, dens) in ((0, 60, 420, .5), (-40, -650, 380, .7), (260, -60, 360, .5), (-300, 320, 300, .35)):
            a = eas.spawn_actor_from_class(unreal.LocalFogVolume, fr.vec(CX + x, CZ + z, M["wl"] + rad * .12))
            a.set_actor_label(f"Valley_Fog_{fog}"); a.set_folder_path("Jinnistan/Valley")
            a.set_actor_scale3d(unreal.Vector(rad / 5, rad / 5, rad / 12))
            comp = a.get_component_by_class(unreal.LocalFogVolumeComponent)
            for k_, v_ in (("radial_fog_extinction", dens), ("height_fog_extinction", dens * .6), ("fog_albedo", unreal.LinearColor(.86, .9, .95, 1))):
                try:
                    comp.set_editor_property(k_, v_)
                except Exception as e:
                    log(f"fog {k_}: {e}")
            fog += 1
    except Exception as e:
        log(f"local fog volumes not available: {e}")
    ok = placed == len(P) and nt == len(M["tiles"])
    if ok:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        log(f"SAVED: valley with {nt} terrain tiles, {placed:,} plants, {len(kit)} wooden pieces, {fog} fog volumes")
    else:
        log("ABORT, nothing saved")
    log("ALL DONE")


main()
