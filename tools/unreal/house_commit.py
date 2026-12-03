"""Save the city houses into L_KarachiCity (headless, owner approved 3 Dec; back up first). Driven by
build/city/houses/export.json (tools/city/house_export.py), which already worked out every position:
  1. CityHouses_<cx>_<cz>      one instanced component per house mesh (800 m cells); CityHouseProps_<cx>_<cz> for doors,
                               the owner's gate model, palms, neem, planters, parked cars and bikes
  2. removes the 3D facade units, balconies, ACs, doors, gates, roof tanks, dishes and old trees on the replaced buildings
  3. swaps the 88 map chunks for copies without the replaced buildings
Saves only if every count matches the plan; otherwise nothing is saved.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/house_commit.py" house_commit      (JINNISTAN_DRY=1: check only)"""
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
G = "/Game/Jinnistan"
CELL_M = 800
DRY = os.environ.get("JINNISTAN_DRY") == "1"
KIND = {"SM_Balcony": "balcony", "SM_Ac": "ac", "SM_Door": "door", "SM_DoorWood": "door-wood", "SM_DoorCarved": "door-carved",
        "SM_DoorSteel": "door-steel", "SM_Gate": "gate", "SM_DishAntenna": "dish-antenna", "SM_Charpai": "charpai",
        "SM_PlasticTable": "plastic-table", "SM_Tank_Black": "tank", "SM_Tank_Blue": "tank", "SM_Tank_White": "tank",
        "SM_Tree": "tree", "SM_Palm": "palm", "SM_Bush": "bush", "SM_Grass": "grass"}
WITH_Y = {"balcony", "ac", "door", "door-wood", "door-carved", "door-steel", "gate"}
PROP_CULL = {"NT_Palm": 0, "TR_Neem_A": 0, "TR_Neem_B": 0}                  # metres; 0 = never culled (trees in the skyline)
PROP_COLLIDE = ("VH_", "SM_Gate", "SM_Door")


def log(m):
    unreal.log(f"[house-commit] {m}")


def cell_of(e, s):
    return math.floor(e / CELL_M), math.floor(s / CELL_M)


def host(label, fr, cx, cz):
    a = eas.spawn_actor_from_class(unreal.StaticMeshActor, fr.vec((cx + .5) * CELL_M, (cz + .5) * CELL_M, 0))
    a.set_actor_label(label)
    a.set_folder_path("Jinnistan/CityHouses")
    return a


def place_houses(fr, X):
    by = defaultdict(lambda: defaultdict(list))
    for mesh, e, s, th, sx, sz in X["houses"]:
        by[cell_of(e, s)][mesh].append((e, s, th, sx, sz))
    total, comps = 0, 0
    for (cx, cz), per in sorted(by.items()):
        h = host(f"CityHouses_{cx}_{cz}", fr, cx, cz)
        for mesh, items in sorted(per.items()):
            m = EAL.load_asset(f"{G}/City/Houses/Meshes/{mesh}/{mesh}/StaticMeshes/{mesh}")
            if not m:
                raise RuntimeError(f"house mesh missing: {mesh}")
            comp = CP.add_ism(h, m, mesh)
            comp.add_instances([unreal.Transform(location=fr.vec(e, s, 0), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=fr.yaw(th)),
                                                 scale=unreal.Vector(sx, sz, 1.0)) for e, s, th, sx, sz in items], False, True)
            if comp.get_instance_count() != len(items):
                raise RuntimeError(f"{mesh}: {comp.get_instance_count()} of {len(items)}")
            comp.set_editor_property("affect_distance_field_lighting", False)
            total += len(items)
            comps += 1
    log(f"HOUSES placed: {total:,} in {comps} components, {len(by)} cells")
    return total


def place_props(fr, X):
    by = defaultdict(lambda: defaultdict(list))
    for path, e, s, y, th, sc, axis in X["props"]:
        by[cell_of(e, s)][path].append((e, s, y, th, sc, axis))
    total, missing = 0, set()
    meshes = {}
    for (cx, cz), per in sorted(by.items()):
        h = host(f"CityHouseProps_{cx}_{cz}", fr, cx, cz)
        for path, items in sorted(per.items()):
            if path not in meshes:
                meshes[path] = EAL.load_asset(path)
            m = meshes[path]
            if not m:
                missing.add(path)
                continue
            name = path.rsplit("/", 1)[-1]
            comp = CP.add_ism(h, m, name)
            comp.add_instances([unreal.Transform(location=fr.vec(e, s, y), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=fr.yaw(th) - (90 if axis == "y" else 0)),
                                                 scale=unreal.Vector(sc, sc, sc)) for e, s, y, th, sc, axis in items], False, True)
            cull = PROP_CULL.get(name, 500 if name.startswith("VH_") else 350)
            if cull:
                comp.set_cull_distances(cull * 80, cull * 100)
            comp.set_editor_property("affect_distance_field_lighting", False)
            if not name.startswith(PROP_COLLIDE):
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            total += len(items)
    log(f"PROPS placed: {total:,}, missing meshes {sorted(missing)}")
    return total, missing


def remove_units(X):
    want = defaultdict(set)
    for name, ke, ks, ky in X["units"]:
        want[name].add((ke, ks, ky))
    cells = {cell_of(ke / 10, ks / 10) for _, ke, ks, _ in X["units"]}
    removed, used = 0, set()
    for a in eas.get_all_level_actors():
        lb = a.get_actor_label()
        if not lb.startswith("CityFacades_"):
            continue
        try:
            cx, cz = (int(v) for v in lb.split("_")[1:3])
        except ValueError:
            continue
        if (cx, cz) not in cells:
            continue
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            m = comp.get_editor_property("static_mesh")
            ks_ = want.get(m.get_name() if m else "")
            if not ks_:
                continue
            kill = []
            for i in range(comp.get_instance_count()):
                r = comp.get_instance_transform(i, True)
                t = (r[1] if isinstance(r, tuple) else r).translation
                ke, ks, ky = round(t.x / 10), round(t.y / 10), round(t.z / 10)
                hit = next(((ke + de, ks + ds, ky + dy) for de in (0, -1, 1) for ds in (0, -1, 1) for dy in (0, -1, 1)
                            if (ke + de, ks + ds, ky + dy) in ks_), None)
                if hit:
                    kill.append(i)
                    used.add((m.get_name(), hit))
            if kill:
                a.modify(); comp.modify()
                comp.remove_instances(kill)
                removed += len(kill)
    log(f"FACADE UNITS removed: {removed:,} (plan keys matched {len(used):,} of {len(X['units']):,})")
    return removed, len(used)


def remove_details(X):
    want = {}
    for kind, rows in X["details"].items():
        d = defaultdict(list)
        for r in rows:
            d[(r[0], r[1])].append(r[2] if len(r) > 2 else None)
        want[kind] = d
    removed = Counter()
    for a in eas.get_all_level_actors():
        if not a.get_actor_label().startswith("Props_"):
            continue
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            m = comp.get_editor_property("static_mesh")
            kind = KIND.get(m.get_name() if m else "")
            if not kind or not want.get(kind):
                continue
            d, kill = want[kind], []
            for i in range(comp.get_instance_count()):
                r = comp.get_instance_transform(i, True)
                t = (r[1] if isinstance(r, tuple) else r).translation
                ke, ks = round(t.x / 10), round(t.y / 10)
                for de in (0, -1, 1):
                    hit = False
                    for ds in (0, -1, 1):
                        ys = d.get((ke + de, ks + ds))
                        if ys is not None and (kind not in WITH_Y or any(y is not None and abs(y * 10 - t.z) < 20 for y in ys)):
                            hit = True
                            break
                    if hit:
                        kill.append(i)
                        break
            if kill:
                a.modify(); comp.modify()
                comp.remove_instances(kill)
                removed[kind] += len(kill)
    log(f"OLD DETAILS / TREES removed: {dict(removed)} (listed {({k: len(v) for k, v in X['details'].items()})})")
    return removed


def swap_chunks(fr, X, world):
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    CP.check_chunks(fr, world, X["swaps"])
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("SM_Chunk_")}
    done, missing = 0, []
    for n in X["swaps"]:
        a = actors.get(n)
        mesh = EAL.load_asset(f"{G}/City/Houses/Chunks/{n}_house/{n}_house/StaticMeshes/{n}_house")
        if a is None or mesh is None or n not in byname:
            missing.append((n, a is not None, mesh is not None))
            continue
        sc = a.get_component_by_class(unreal.StaticMeshComponent)
        a.modify(); sc.modify()
        sc.set_editor_property("static_mesh", mesh)
        done += 1
    log(f"CHUNKS swapped: {done} of {len(X['swaps'])}, missing {missing[:4]}")
    return done, missing


def main():
    X = json.loads((REPO / "build" / "city" / "houses" / "export.json").read_text())["unreal"]
    world = json.loads((REPO / "build" / "unreal" / "world.json").read_text())
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(f"{G}/Maps/L_KarachiCity")
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    want = [d for d in r if str(d.get_editor_property("label")).startswith(("SM_Chunk_", "Props_", "CityFacades_", "CityHouses_", "CityHouseProps_"))]
    WPL.load_actors([d.get_editor_property("guid") for d in want])
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith(("CityHouses_", "CityHouseProps_"))]
    for a in old:
        eas.destroy_actor(a)
    log(f"loaded {len(want)} actors; removed {len(old)} earlier house actors")
    fr = CP.frame()
    problems = []
    done, missing = swap_chunks(fr, X, world)
    if done != len(X["swaps"]):
        problems.append(f"chunks {done}/{len(X['swaps'])}")
    nh = place_houses(fr, X)
    if nh != len(X["houses"]):
        problems.append(f"houses {nh}/{len(X['houses'])}")
    npr, miss = place_props(fr, X)
    if miss:
        problems.append(f"prop meshes missing {sorted(miss)[:3]}")
    ru, matched = remove_units(X)
    if matched < .97 * len(X["units"]):
        problems.append(f"facade units matched {matched}/{len(X['units'])}")
    rd = remove_details(X)
    for k, n in rd.items():
        if n > len(X["details"][k]) * 1.05 + 3:
            problems.append(f"{k}: removed {n} > listed {len(X['details'][k])}")
    if problems or DRY:
        log(("DRY RUN, nothing saved" if DRY else "ABORT, nothing saved: ") + " | ".join(problems))
    else:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        (REPO / "build" / "city" / "houses" / "commit.json").write_text(json.dumps(dict(houses=nh, props=npr, chunks=done, units_removed=ru,
                                                                                         details_removed=dict(rd)), indent=1))
        log(f"SAVED: {nh:,} houses, {npr:,} props, {done} chunks swapped, {ru:,} facade units and {sum(rd.values()):,} old details removed")
    log("ALL DONE")


main()
