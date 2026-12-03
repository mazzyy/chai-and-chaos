"""Save the Karachi thorn forest (build/city/forest/forest.json, tools/city/forest_place.py) into L_KarachiCity:
  CityForest_<cx>_<cz>          one instanced component per plant mesh (800 m cells), cull distances per kind
  CityForestGround_<chunk>      dusty-earth overlay per map chunk
  removes the old map trees / palms / bushes / grass that stood on the forest land
Saves only if every count matches (JINNISTAN_DRY=1: check only). Back up first.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/forest_commit.py" forest_commit"""
import json
import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
import unreal
sys.dont_write_bytecode = True
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import city_place as CP  # noqa: E402
EAL = unreal.EditorAssetLibrary
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
R = "/Game/Jinnistan/City/Forest"
CELL_M = 800
DRY = os.environ.get("JINNISTAN_DRY") == "1"
# kind -> (cull start m, cull end m, cast shadow, collision)
KIND = {"kikar": (1100, 1400, True, True), "mesquite": (1000, 1300, True, True), "neem": (1100, 1400, True, True),
        "thicket": (700, 900, True, False), "shrub": (300, 400, True, False), "log": (250, 320, True, True),
        "rock": (450, 600, True, True), "dryshrub": (110, 150, False, False), "deadwood": (90, 120, False, False),
        "drygrass": (70, 100, False, False)}
PREFIX = {"Trees": "tree", "Palms": "palm", "Bushes": "bush", "Grass": "grass"}


def log(m):
    unreal.log(f"[forest-commit] {m}")


def main():
    F = json.loads((REPO / "build" / "city" / "forest" / "forest.json").read_text())
    world = json.loads((REPO / "build" / "unreal" / "world.json").read_text())
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(("Props_", "CityForest"))])
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("CityForest")]
    for a in old:
        eas.destroy_actor(a)
    log(f"removed {len(old)} earlier forest actors")
    fr = CP.frame()
    by = defaultdict(lambda: defaultdict(list))
    for m, e, s, y, th, sc in F["items"]:
        by[(math.floor(e / CELL_M), math.floor(s / CELL_M))][m].append((e, s, y, th, sc))
    placed, comps, meshes = 0, 0, {}
    for (cx, cz), per in sorted(by.items()):
        h = eas.spawn_actor_from_class(unreal.StaticMeshActor, fr.vec((cx + .5) * CELL_M, (cz + .5) * CELL_M, 0))
        h.set_actor_label(f"CityForest_{cx}_{cz}")
        h.set_folder_path("Jinnistan/CityForest")
        for m, items in sorted(per.items()):
            if m not in meshes:
                meshes[m] = EAL.load_asset(f"{R}/Meshes/{m}/{m}/StaticMeshes/{m}")
                if not meshes[m]:
                    raise RuntimeError(f"forest mesh missing: {m}")
            comp = CP.add_ism(h, meshes[m], m)
            comp.add_instances([unreal.Transform(location=fr.vec(e, s, y), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=fr.yaw(th)),
                                                 scale=unreal.Vector(sc, sc, sc)) for e, s, y, th, sc in items], False, True)
            if comp.get_instance_count() != len(items):
                raise RuntimeError(f"{m}: {comp.get_instance_count()} of {len(items)}")
            c0, c1, shadow, collide = KIND[m.split("_")[1]]
            comp.set_cull_distances(c0 * 100, c1 * 100)
            comp.set_cast_shadow(shadow)
            comp.set_editor_property("affect_distance_field_lighting", False)
            if not collide:
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            placed += len(items)
            comps += 1
    log(f"PLANTS placed: {placed:,} in {comps} components, {len(by)} cells")
    ground = 0
    for name in F["grounds"]:
        chunk = name[:-len("_forest")]
        mesh = EAL.load_asset(f"{R}/Ground/{name}/{name}/StaticMeshes/{name}")
        c = byname.get(chunk)
        if mesh is None or c is None:
            continue
        a = eas.spawn_actor_from_object(mesh, fr.vec(c["east"], c["south"], 0))
        a.set_actor_label(f"CityForestGround_{chunk}")
        a.set_folder_path("Jinnistan/CityForest")
        sc = a.get_component_by_class(unreal.StaticMeshComponent)
        sc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        sc.set_cast_shadow(False)
        sc.set_editor_property("affect_distance_field_lighting", False)
        ground += 1
    log(f"GROUND overlays placed: {ground} of {len(F['grounds'])}")
    want = {k: {(a, b) for a, b in v} for k, v in F["remove"].items()}
    removed = Counter()
    for a in eas.get_all_level_actors():
        if not a.get_actor_label().startswith("Props_"):
            continue
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            kind = next((v for p, v in PREFIX.items() if comp.get_name().startswith(p)), None)
            if not kind or not want.get(kind):
                continue
            kill = []
            for i in range(comp.get_instance_count()):
                t = comp.get_instance_transform(i, True)
                t = (t[1] if isinstance(t, tuple) else t).translation
                ke, ks = round(t.x / 10), round(t.y / 10)
                if any((ke + de, ks + ds) in want[kind] for de in (0, -1, 1) for ds in (0, -1, 1)):
                    kill.append(i)
            if kill:
                a.modify(); comp.modify()
                comp.remove_instances(kill)
                removed[kind] += len(kill)
    listed = {k: len(v) for k, v in want.items()}
    log(f"OLD PLANTS removed {dict(removed)} of listed {listed}")
    problems = []
    if placed != len(F["items"]):
        problems.append(f"plants {placed}/{len(F['items'])}")
    if ground != len(F["grounds"]):
        problems.append(f"ground {ground}/{len(F['grounds'])}")
    for k, n in removed.items():
        if n > listed.get(k, 0) * 1.05 + 3:
            problems.append(f"{k} removed {n} > {listed.get(k)}")
    if problems or DRY:
        log(("DRY RUN, nothing saved " if DRY else "ABORT, nothing saved: ") + " | ".join(problems))
    else:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        (REPO / "build" / "city" / "forest" / "commit.json").write_text(json.dumps(dict(plants=placed, ground=ground, removed=dict(removed)), indent=1))
        log(f"SAVED: {placed:,} plants, {ground} ground overlays, {sum(removed.values()):,} old plants removed")
    log("ALL DONE")


main()
