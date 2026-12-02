"""Save the 3D city facades into L_KarachiCity (headless, after the owner's approval; back up first).
Loads every map chunk and prop cell, runs city_place.place() for the whole city, checks the result against the plan and
saves only if every check passes (otherwise the level is left untouched).
  tools/unreal/check/headless.sh tools/unreal/city_commit.py"""
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import unreal

sys.dont_write_bytecode = True
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import city_place as CP  # noqa: E402

WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def log(m):
    unreal.log(f"[city-commit] {m}")


def detail_counts():
    c = Counter()
    for a in eas.get_all_level_actors():
        if a.get_actor_label().startswith("Props_"):
            for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
                m = comp.get_editor_property("static_mesh")
                k = CP.DETAIL_MESH.get(m.get_name() if m else "")
                if k:
                    c[k] += comp.get_instance_count()
    return c


unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
want = [d for d in r if str(d.get_editor_property("label")).startswith(("SM_Chunk_", "Props_", "CityFacades_"))]
WPL.load_actors([d.get_editor_property("guid") for d in want])
labels = [a.get_actor_label() for a in eas.get_all_level_actors()]
log(f"{len(r)} actors in the level, loaded {len(want)}: chunks {sum(l.startswith('SM_Chunk_') for l in labels)}, prop cells {sum(l.startswith('Props_') for l in labels)}")
plan = json.loads((REPO / "build" / "city" / "plan.json").read_text())
missing_chunks = [n for n in plan["chunks"] if n not in set(labels)]
if missing_chunks:
    raise SystemExit(f"[city-commit] ABORT: plan chunks not in the level: {missing_chunks[:5]}")
before = detail_counts()
log(f"old details before: {dict(before)}")
res = CP.place(None)
after = detail_counts()
log(f"old details after: {dict(after)}")
planned = sum(len(v) for v in plan["chunks"].values())
cuts = sum(1 for v in plan["cuts"].values() if v)
problems = []
if res["units"] != planned:
    problems.append(f"units {res['units']} != planned {planned}")
if res["swapped"] != cuts or res["missing"]:
    problems.append(f"chunks swapped {res['swapped']} of {cuts}, missing {res['missing'][:3]}")
for k, n in res["wanted"].items():
    got = res["removed"].get(k, 0)
    if got < n * 0.995 or got > n:                     # every listed entry can be used once, so never more than n
        problems.append(f"{k}: removed {got} of {n}")
    if before[k] - after[k] != got:
        problems.append(f"{k}: count went {before[k]} -> {after[k]}, removed says {got}")
if problems:
    log("ABORT, nothing saved: " + " | ".join(problems))
else:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    (REPO / "build" / "city" / "commit.json").write_text(json.dumps(dict(units=res["units"], swapped=res["swapped"], removed=res["removed"],
                                                                        details_after=dict(after)), indent=1))
    log(f"SAVED: {res['units']:,} facade units, {res['swapped']} chunks swapped, old details removed {res['removed']}")
log("ALL DONE")
