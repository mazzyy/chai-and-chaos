"""Put the 3D city facades into the OPEN level (assets from tools/unreal/city_import.py, plan from tools/city/plan.py):
  1. checks that the map chunks stand where world.json says (the plan is computed from world.json) and stops if not
  2. one host actor per 800 m cell (CityFacades_<cx>_<cz>) with one instanced component per facade unit; the wall colour
     of every building rides in per-instance custom data (M_CitySkin)
  3. swaps the chunks that have shops for the cut copies (old wall removed behind shops and sign bands)
  4. removes the old balcony / AC / door / gate instances that sat on walls which now have 3D facades
place(area) does it for a box only (east0, south0, east1, south1 in world.json metres). Saves nothing: see city_commit.py."""
import json
import math
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ.setdefault("JINNISTAN_UNREAL_EXPORT", str(REPO / "build" / "unreal"))
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

EAL = unreal.EditorAssetLibrary
CITY = f"{iw.GAME_ROOT}/City"
CELL_M = 800
CULL_START_M, CULL_END_M = 700, 900          # beyond this the old flat walls (still behind the units) take over
COLLIDE = ("_shop", "_door")                 # only shop and door units block the player (the old walls still collide)
DETAIL_MESH = {"SM_Balcony": "balcony", "SM_Ac": "ac", "SM_Door": "door", "SM_DoorWood": "door-wood",
               "SM_DoorCarved": "door-carved", "SM_DoorSteel": "door-steel", "SM_Gate": "gate"}
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def log(m):
    unreal.log(f"[city-place] {m}")


def inside(area, e, s, pad=0.0):
    return area is None or (area[0] - pad <= e <= area[2] + pad and area[1] - pad <= s <= area[3] + pad)


def frame():
    cal = EAL.load_asset(f"{iw.GAME_ROOT}/Props/SM_Calibration/StaticMeshes/SM_Calibration")
    fr = iw.Frame(cal)
    for (e, s, u), want in (((1, 0, 0), (100, 0, 0)), ((0, 1, 0), (0, 100, 0)), ((0, 0, 1), (0, 0, 100))):
        v = fr.vec(e, s, u)
        if max(abs(v.x - want[0]), abs(v.y - want[1]), abs(v.z - want[2])) > .01:
            raise RuntimeError(f"unexpected world frame: {e, s, u} -> {v}")
    return fr


def check_chunks(fr, world, names):
    """every chunk in the plan must stand at world.json (east, south), unrotated, unscaled"""
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("SM_Chunk_")}
    bad, seen = [], 0
    for n in names:
        a = actors.get(n)
        if a is None:
            continue                                   # not loaded (World Partition) in this editor session
        seen += 1
        want = fr.vec(byname[n]["east"], byname[n]["south"], 0)
        loc, rot, sc = a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
        d = max(abs(loc.x - want.x), abs(loc.y - want.y), abs(loc.z - want.z))
        if d > 1.0 or abs(rot.yaw) + abs(rot.pitch) + abs(rot.roll) > .01 or abs(sc.x - 1) + abs(sc.y - 1) + abs(sc.z - 1) > 1e-4:
            bad.append((n, round(d, 1), rot.yaw, sc.x))
    log(f"chunk positions: {seen} checked, {len(bad)} wrong {bad[:3]}")
    if bad:
        raise RuntimeError(f"chunks not where world.json says: {bad[:5]}")
    return seen


def add_ism(host, mesh, label):
    root = sds.k2_gather_subobject_data_for_instance(host)[0]
    params = unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.InstancedStaticMeshComponent, blueprint_context=None)
    handle, fail = sds.add_new_subobject(params)
    if str(fail):
        raise RuntimeError(f"could not add ISM {label}: {fail}")
    try:
        sds.rename_subobject(handle, unreal.Text(label))
    except Exception:
        pass
    comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle))
    comp.set_static_mesh(mesh)
    return comp


def lin(c):
    return [((c >> 16 & 255) / 255) ** 2.2, ((c >> 8 & 255) / 255) ** 2.2, ((c & 255) / 255) ** 2.2]


def clear_old():
    n = 0
    for a in eas.get_all_level_actors():
        if a.get_actor_label().startswith("CityFacades_"):
            eas.destroy_actor(a)
            n += 1
    if n:
        log(f"removed {n} old CityFacades actors")


def place_units(fr, plan, area):
    by_cell = defaultdict(lambda: defaultdict(list))
    for us in plan["chunks"].values():
        for u in us:
            if inside(area, u[1], u[2]):
                by_cell[(math.floor(u[1] / CELL_M), math.floor(u[2] / CELL_M))][u[0]].append(u)
    meshes, total, comps, t0 = {}, 0, 0, time.time()
    for (cx, cz), per in sorted(by_cell.items()):
        host = eas.spawn_actor_from_class(unreal.StaticMeshActor, fr.vec((cx + .5) * CELL_M, (cz + .5) * CELL_M, 0))
        host.set_actor_label(f"CityFacades_{cx}_{cz}")
        host.set_folder_path("Jinnistan/CityFacades")
        for name, items in sorted(per.items()):
            if name not in meshes:
                meshes[name] = EAL.load_asset(f"{CITY}/Units/{name}/{name}/StaticMeshes/{name}")
                if not meshes[name]:
                    raise RuntimeError(f"unit mesh missing: {name}")
            comp = add_ism(host, meshes[name], name)
            comp.set_num_custom_data_floats(3)
            tfs = [unreal.Transform(location=fr.vec(e, s, y), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=fr.yaw(th)),
                                    scale=unreal.Vector(1.0, sz, sy)) for _, e, s, y, th, sz, sy, tint in items]
            comp.add_instances(tfs, False, True)
            if comp.get_instance_count() != len(items):
                raise RuntimeError(f"{name}: {comp.get_instance_count()} instances, wanted {len(items)}")
            last = len(items) - 1
            for i, it in enumerate(items):
                for k, v in enumerate(lin(it[7])):
                    comp.set_custom_data_value(i, k, v, i == last and k == 2)   # the last write refreshes the render state
            comp.set_cull_distances(CULL_START_M * 100, CULL_END_M * 100)
            comp.set_editor_property("affect_distance_field_lighting", False)   # detailed meshes: no Lumen blotches
            if not any(c in name for c in COLLIDE):
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            total += len(items)
            comps += 1
        log(f"cell {cx},{cz}: {sum(len(v) for v in per.values()):,} units in {len(per)} components ({time.time() - t0:.0f}s)")
    log(f"UNITS placed: {total:,} instances, {comps:,} components, {len(by_cell)} host actors")
    return total


def swap_chunks(plan, world, area):
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("SM_Chunk_")}
    done, missing = 0, []
    for name, cuts in plan["cuts"].items():
        if not cuts:
            continue
        c = byname[name]
        if area is not None and not (c["east"] < area[2] and c["east"] + 400 > area[0] and c["south"] < area[3] and c["south"] + 400 > area[1]):
            continue
        a = actors.get(name)
        mesh = EAL.load_asset(f"{CITY}/Chunks/{name}_city/{name}_city/StaticMeshes/{name}_city")
        if a is None or mesh is None:
            missing.append((name, a is not None, mesh is not None))
            continue
        sc = a.get_component_by_class(unreal.StaticMeshComponent)
        a.modify(); sc.modify()
        sc.set_editor_property("static_mesh", mesh)
        done += 1
    log(f"CHUNKS swapped to cut copies: {done}, not found {missing[:4]}")
    return done, missing


def remove_details(area):
    kill = json.loads((REPO / "build" / "city" / "kill.json").read_text())
    # position (0.1 m) -> heights listed there (balconies of several storeys share one position); each entry is used once
    keys, want = {}, {}
    for k, v in kill.items():
        d = defaultdict(list)
        for e, s, up in v:
            if inside(area, e, s):
                d[(round(e * 10), round(s * 10))].append([up, False])
        keys[k], want[k] = d, sum(len(x) for x in d.values())
    removed = defaultdict(int)
    for a in eas.get_all_level_actors():
        if not a.get_actor_label().startswith("Props_"):
            continue
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            m = comp.get_editor_property("static_mesh")
            kind = DETAIL_MESH.get(m.get_name() if m else "")
            if not kind or not keys.get(kind):
                continue
            ks, out = keys[kind], []
            for i in range(comp.get_instance_count()):
                r = comp.get_instance_transform(i, True)
                t = (r[1] if isinstance(r, tuple) else r).translation
                ke, kz = round(t.x / 10), round(t.y / 10)   # cm -> 0.1 m
                hit = None
                for de in (0, -1, 1):
                    for ds in (0, -1, 1):
                        for ent in ks.get((ke + de, kz + ds), ()):
                            if not ent[1] and abs(ent[0] * 100 - t.z) < 20:
                                hit = ent
                                break
                        if hit:
                            break
                    if hit:
                        break
                if hit:
                    hit[1] = True
                    out.append(i)
            if out:
                a.modify(); comp.modify()
                comp.remove_instances(out)
                removed[kind] += len(out)
    log(f"OLD DETAILS removed {dict(removed)} of {want}")
    return dict(removed), want


def place(area=None):
    t0 = time.time()
    world = json.loads((Path(os.environ["JINNISTAN_UNREAL_EXPORT"]) / "world.json").read_text())
    plan = json.loads((REPO / "build" / "city" / "plan.json").read_text())
    fr = frame()
    names = [n for n in plan["chunks"] if area is None or True]
    check_chunks(fr, world, names)
    clear_old()
    n = place_units(fr, plan, area)
    sw, missing = swap_chunks(plan, world, area)
    rem, want = remove_details(area)
    log(f"DONE in {time.time() - t0:.0f}s")
    return dict(units=n, swapped=sw, missing=missing, removed=rem, wanted=want)
