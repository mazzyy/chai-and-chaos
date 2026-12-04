"""Undo tools/unreal/forest_commit.py inside the editor (owner, 4 Dec: the forest belongs outside the city):
  deletes the CityForest_* / CityForestGround_* actors and puts the old map trees / palms / bushes / grass that the forest
  had replaced back into their Props_<cx>_<cz> components, with the transforms import_world.py gave them.
Saves only if every listed plant went back and no forest actor is left.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/forest_uncommit.py" forest_uncommit"""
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
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
LABEL = {"tree": "Trees", "palm": "Palms", "bush": "Bushes", "grass": "Grass"}
CELL_M = 800


def log(m):
    unreal.log(f"[forest-undo] {m}")


def scale(kind, h, seed):
    """the same per-instance scale as import_world.place_instances"""
    if kind == "tree":
        k = h * (1.15 + (seed * 7.3 % 1) * 0.45)
        return k, k, h
    if kind == "grass":
        k = h * (0.8 + (seed * 5.1 % 1) * 0.5)
        return k, k, h
    return h, h, h


def main():
    F = json.loads((REPO / "build" / "city" / "forest" / "forest.json").read_text())
    world = json.loads((REPO / "build" / "unreal" / "world.json").read_text())
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(("Props_", "CityForest"))])
    gone = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("CityForest")]
    for a in gone:
        eas.destroy_actor(a)
    log(f"forest actors deleted: {len(gone)}")
    fr = CP.frame()
    rows = {}
    for kind in LABEL:
        keys = {(a, b) for a, b in F["remove"].get(kind, [])}
        rows[kind] = [r_ for r_ in world["instances"].get(kind, []) if (round(r_[0] * 10), round(r_[1] * 10)) in keys]
    want = {k: len(F["remove"].get(k, [])) for k in LABEL}
    props = {a.get_actor_label(): a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("Props_")}
    added, missing = Counter(), []
    for kind, items in rows.items():
        by = defaultdict(list)
        for e, s, h, seed in items:
            by[(math.floor(e / CELL_M), math.floor(s / CELL_M))].append((e, s, h, seed))
        for (cx, cz), its in by.items():
            a = props.get(f"Props_{cx}_{cz}")
            comp = None
            if a is not None:
                comp = next((c for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent) if c.get_name().startswith(LABEL[kind])), None)
            if comp is None:
                missing.append((kind, cx, cz, len(its)))
                continue
            a.modify(); comp.modify()
            tfs = []
            for e, s, h, seed in its:
                sx, sy, sz = scale(kind, h, seed)
                tfs.append(unreal.Transform(location=fr.vec(e, s, 0), rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=seed * 360), scale=unreal.Vector(sx, sy, sz)))
            comp.add_instances(tfs, False, True)
            added[kind] += len(tfs)
    log(f"old plants put back: {dict(added)} of {want}; no component for {missing[:5]}")
    left = [a for a in eas.get_all_level_actors() if a.get_actor_label().startswith("CityForest")]
    ok = not left and all(added[k] == want[k] for k in LABEL) and not missing
    if ok:
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
        unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        (REPO / "build" / "city" / "forest" / "commit.json").write_text(json.dumps(dict(undone=True, restored=dict(added)), indent=1))
        log(f"SAVED: forest removed from the city, {sum(added.values()):,} old plants back")
    else:
        log(f"ABORT, nothing saved (left {len(left)}, added {dict(added)}, want {want})")
    log("ALL DONE")


main()
