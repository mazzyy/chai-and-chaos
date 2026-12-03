"""Follow-up to house_commit.py: the map trees / palms / bushes / grass that stand inside the new houses. Their Props_
components were switched to the nature meshes (nature_place.py: NT_Tree*, NT_Palm, NT_Bush, NT_Grass*), so they are found
by component name (Trees*, Palms*, Bushes*, Grass*) instead of mesh name. Saves only if no more than listed are removed.
  tools/unreal/check/headless.sh "$PWD/tools/unreal/house_trees_fix.py" house_trees_fix"""
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
import unreal
REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
PREFIX = {"Trees": "tree", "Palms": "palm", "Bushes": "bush", "Grass": "grass"}


def log(m):
    unreal.log(f"[house-trees] {m}")


X = json.loads((REPO / "build" / "city" / "houses" / "export.json").read_text())["unreal"]["details"]
want = {k: {(r[0], r[1]) for r in X.get(k, [])} for k in PREFIX.values()}
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith("Props_")])
removed, comps = Counter(), Counter()
for a in eas.get_all_level_actors():
    if not a.get_actor_label().startswith("Props_"):
        continue
    for comp in a.get_components_by_class(unreal.InstancedStaticMeshComponent):
        kind = next((v for p, v in PREFIX.items() if comp.get_name().startswith(p)), None)
        if not kind or not want[kind]:
            continue
        comps[kind] += 1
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
log(f"components looked at {dict(comps)}; removed {dict(removed)} of listed {listed}")
bad = [k for k in removed if removed[k] > listed[k] * 1.05 + 3]
if bad or not removed:
    log(f"ABORT, nothing saved: {bad or 'nothing matched'}")
else:
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
    log(f"SAVED: {sum(removed.values())} trees / palms / bushes / grass removed from inside the houses")
log("ALL DONE")
