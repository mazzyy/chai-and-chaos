"""Save the street-dressing layer into L_KarachiCity (assets from dress_import.py; back up first):
  CityDress_<cx>_<cz>          one instanced component per kit piece in 800 m cells (roads.json + plots.json); boundary
                               walls / piers / huts carry their plot colour in per-instance custom data (MI_City_skin)
  CityDressOverlay_<chunk>_<layer>   the flat overlays, at the chunk's north-west corner like the map chunks
Re-running replaces the earlier dressing. Saves only if every count matches (JINNISTAN_DRY=1: check only).
  tools/unreal/check/headless.sh "$PWD/tools/unreal/dress_commit.py" dress_commit"""
import json
import math
import os
import sys
import time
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
DEST = f"{G}/City/Dress"
D = REPO / "build" / "city" / "dress"
CELL_M = 800
DRY = os.environ.get("JINNISTAN_DRY") == "1"
# name prefix -> (cull start m, cull end m, casts shadow, collides)
RULES = [("DK_Manhole", 110, 150, False, False), ("DK_Grate", 110, 150, False, False), ("DK_Litter", 80, 110, False, False),
         ("DK_Rubble", 200, 260, True, False), ("DK_Breaker", 200, 260, False, False), ("DK_Sign_", 300, 380, True, True),
         ("DK_Pole", 450, 550, True, True), ("DK_Signal", 450, 550, True, True), ("DK_Jersey", 400, 500, True, True),
         ("DK_Shelter", 450, 550, True, True), ("DK_Billboard", 900, 1100, True, True), ("DK_Wall", 600, 750, True, True),
         ("DK_Pier", 600, 750, True, True), ("DK_Gate", 350, 450, True, True), ("DK_Hut", 500, 600, True, True),
         ("DK_Shed", 500, 600, True, True), ("SM_Bush", 300, 380, True, False)]
OVERLAY_DRAW_M = {"road": 700, "plot": 600}


def log(m):
    unreal.log(f"[dress-commit] {m}")


def mesh_path(name):
    if name.startswith("P:"):
        n = name[2:]
        return f"{G}/Props/{n}/StaticMeshes/{n}"
    return f"{DEST}/Meshes/{name}/{name}/StaticMeshes/{name}"


def place_items(fr, items):
    by = defaultdict(lambda: defaultdict(list))
    for it in items:
        by[(math.floor(it[1] / CELL_M), math.floor(it[2] / CELL_M))][it[0]].append(it)
    meshes, total, comps, t0 = {}, 0, 0, time.time()
    for (cx, cz), per in sorted(by.items()):
        h = eas.spawn_actor_from_class(unreal.StaticMeshActor, fr.vec((cx + .5) * CELL_M, (cz + .5) * CELL_M, 0))
        h.set_actor_label(f"CityDress_{cx}_{cz}")
        h.set_folder_path("Jinnistan/CityDress")
        for name, its in sorted(per.items()):
            if name not in meshes:
                m = EAL.load_asset(mesh_path(name))
                if not m:
                    raise RuntimeError(f"dress mesh missing: {mesh_path(name)}")
                skin = any("City_skin" in (s.get_editor_property("material_interface").get_name() if s.get_editor_property("material_interface") else "")
                           for s in m.get_editor_property("static_materials"))
                meshes[name] = (m, skin)
            m, skin = meshes[name]
            short = name.split(":")[-1]
            comp = CP.add_ism(h, m, short)
            if skin:
                comp.set_num_custom_data_floats(3)
            comp.add_instances([unreal.Transform(location=fr.vec(e, s, y), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=fr.yaw(th)),
                                                 scale=unreal.Vector(so, sa, su)) for _, e, s, y, th, so, sa, su, _t in its], False, True)
            if comp.get_instance_count() != len(its):
                raise RuntimeError(f"{name}: {comp.get_instance_count()} of {len(its)}")
            if skin:
                last = len(its) - 1
                for i, it in enumerate(its):
                    col = CP.lin(it[8])
                    if hasattr(comp, "set_custom_data"):
                        comp.set_custom_data(i, col, i == last)
                    else:
                        for k, v in enumerate(col):
                            comp.set_custom_data_value(i, k, v, i == last and k == 2)
            c0, c1, shadow, collide = next(((a, b, c, d) for p, a, b, c, d in RULES if short.startswith(p)), (300, 400, True, False))
            comp.set_cull_distances(c0 * 100, c1 * 100)
            comp.set_cast_shadow(shadow)
            comp.set_editor_property("affect_distance_field_lighting", False)
            if not collide:
                comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            total += len(its)
            comps += 1
        if len(by) < 40 or cx % 2 == 0:
            log(f"cell {cx},{cz}: {sum(len(v) for v in per.values()):,} pieces ({time.time() - t0:.0f}s)")
    log(f"PIECES placed: {total:,} in {comps} components, {len(by)} cells")
    return total


def place_overlays(fr, world):
    byname = {Path(c["file"]).stem: c for c in world["chunks"] if "file" in c}
    n, missing = 0, []
    for f in sorted((D / "overlay").glob("*.glb")):
        chunk, layer = f.stem.rsplit("_", 1)
        c = byname.get(chunk)
        m = EAL.load_asset(f"{DEST}/Overlay/{f.stem}/{f.stem}/StaticMeshes/{f.stem}")
        if c is None or m is None:
            missing.append(f.stem)
            continue
        a = eas.spawn_actor_from_object(m, fr.vec(c["east"], c["south"], 0))
        a.set_actor_label(f"CityDressOverlay_{f.stem[len('SM_Chunk_'):]}")
        a.set_folder_path("Jinnistan/CityDress")
        sc = a.get_component_by_class(unreal.StaticMeshComponent)
        sc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        sc.set_cast_shadow(False)
        sc.set_editor_property("affect_distance_field_lighting", False)
        sc.set_editor_property("ld_max_draw_distance", OVERLAY_DRAW_M.get(layer, 600) * 100)
        n += 1
    log(f"OVERLAYS placed: {n}, missing {missing[:5]}")
    return n, missing


def main():
    items = json.loads((D / "roads.json").read_text())["items"] + json.loads((D / "plots.json").read_text())["items"]
    world = json.loads((REPO / "build" / "unreal" / "world.json").read_text())
    n_over = len(list((D / "overlay").glob("*.glb")))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(f"{G}/Maps/L_KarachiCity")
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    want = [d for d in r if str(d.get_editor_property("label")).startswith(("CityDress_", "CityDressOverlay_"))]
    WPL.load_actors([d.get_editor_property("guid") for d in want])
    old = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith(("CityDress_", "CityDressOverlay_"))]
    for a in old:
        eas.destroy_actor(a)
    log(f"removed {len(old)} earlier dressing actors; {len(items):,} pieces and {n_over} overlays to place; {dict(Counter(i[0] for i in items).most_common(6))}")
    fr = CP.frame()
    placed = place_items(fr, items)
    no, missing = place_overlays(fr, world)
    problems = []
    if placed != len(items):
        problems.append(f"pieces {placed}/{len(items)}")
    if no != n_over:
        problems.append(f"overlays {no}/{n_over} missing {missing[:3]}")
    if problems or DRY:
        log(("DRY RUN, nothing saved " if DRY else "ABORT, nothing saved: ") + " | ".join(problems))
    else:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        (D / "commit.json").write_text(json.dumps(dict(pieces=placed, overlays=no), indent=1))
        log(f"SAVED: {placed:,} dressing pieces, {no} overlays")
    log("ALL DONE")


main()
