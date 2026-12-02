"""After city_commit.py: reload L_KarachiCity from disk and check the saved city facades against the plan
(instance counts per cell and unit, sampled positions and facing, colour data, swapped chunks, old details).
  tools/unreal/check/headless.sh tools/unreal/city_verify.py"""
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


def log(m):
    unreal.log(f"[city-verify] {m}")


unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
lab = [str(d.get_editor_property("label")) for d in r]
log(f"actors on disk {len(r)}: CityFacades {sum(l.startswith('CityFacades_') for l in lab)}, chunks {sum(l.startswith('SM_Chunk_') for l in lab)}, "
    f"prop cells {sum(l.startswith('Props_') for l in lab)}, hero {sum(l.startswith('HERO_') for l in lab)}")
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(("CityFacades_", "SM_Chunk_", "Props_"))])
plan = json.loads((REPO / "build" / "city" / "plan.json").read_text())
commit = json.loads((REPO / "build" / "city" / "commit.json").read_text())
want = defaultdict(list)
for us in plan["chunks"].values():
    for u in us:
        want[(math.floor(u[1] / CP.CELL_M), math.floor(u[2] / CP.CELL_M), u[0])].append(u)
got, comps, bad_count, worst_p, worst_y, no_data, samples = 0, 0, [], 0.0, 0.0, 0, 0
seen = set()
for a in eas.get_all_level_actors():
    l = a.get_actor_label()
    if not l.startswith("CityFacades_"):
        continue
    cx, cz = (int(v) for v in l.split("_")[1:3])
    for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
        name = comp.get_editor_property("static_mesh").get_name()
        items = want.get((cx, cz, name), [])
        seen.add((cx, cz, name))
        n = comp.get_instance_count()
        got += n
        comps += 1
        if n != len(items):
            bad_count.append((l, name, n, len(items)))
            continue
        if comp.get_editor_property("num_custom_data_floats") != 3:
            no_data += 1
        for i in range(0, n, max(1, n // 10)):
            rr = comp.get_instance_transform(i, True); t = rr[1] if isinstance(rr, tuple) else rr
            u = items[i]
            worst_p = max(worst_p, abs(t.translation.x - u[1] * 100), abs(t.translation.y - u[2] * 100), abs(t.translation.z - u[3] * 100))
            fx = t.rotation.rotator().get_forward_vector()
            worst_y = max(worst_y, math.degrees(math.acos(max(-1, min(1, fx.x * math.cos(u[4]) - fx.y * math.sin(u[4]))))))
            samples += 1
missing = [k for k in want if k not in seen]
log(f"facade units on disk {got:,} in {comps:,} components (planned {sum(len(v) for v in want.values()):,} in {len(want):,}); "
    f"count mismatches {len(bad_count)} {bad_count[:3]}; components missing {len(missing)} {missing[:3]}; without colour data {no_data}")
log(f"sampled {samples:,} instances: worst position error {worst_p:.2f} cm, worst facing error {worst_y:.3f} deg")
cuts = {n for n, v in plan["cuts"].items() if v}
swapped, wrong = 0, []
for a in eas.get_all_level_actors():
    l = a.get_actor_label()
    if l.startswith("SM_Chunk_"):
        m = a.get_component_by_class(unreal.StaticMeshComponent).get_editor_property("static_mesh")
        p = m.get_path_name() if m else ""
        on = "/City/Chunks/" in p
        swapped += on
        if on != (l in cuts):
            wrong.append((l, p.split("/")[-1]))
log(f"chunks using the cut copies {swapped} (planned {len(cuts)}), wrong {len(wrong)} {wrong[:3]}")
det = Counter()
for a in eas.get_all_level_actors():
    if a.get_actor_label().startswith("Props_"):
        for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
            m = comp.get_editor_property("static_mesh")
            k = CP.DETAIL_MESH.get(m.get_name() if m else "")
            if k:
                det[k] += comp.get_instance_count()
diff = {k: (det[k], v) for k, v in commit["details_after"].items() if det[k] != v}
log(f"old details on disk {dict(det)}; differences from the commit {diff}")
ok = not bad_count and not missing and not no_data and worst_p < 1 and worst_y < .1 and not wrong and swapped == len(cuts) and not diff
log("VERIFY " + ("PASSED" if ok else "FAILED"))
