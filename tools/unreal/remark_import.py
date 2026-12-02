"""Re-import the map chunk meshes whose road paint changed (tools/map/remark.py), IN PLACE: same asset paths, so the
level and its actors are not touched. Before each import the mesh's material per slot, Nanite settings and collision
flag are recorded and put back afterwards; every mesh is then checked (path, slots, materials, Nanite, triangles).
List of meshes: build/map/remark_import.json (made by tools/map/remark_list.py).
  tools/unreal/check/headless.sh tools/unreal/remark_import.py"""
import json
import os
import sys
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw  # noqa: E402

iw.FORCE_REIMPORT = True
EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
MARKING = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/Instances/MI_Marking")


def log(m):
    unreal.log(f"[remark-import] {m}")


def state(mesh):
    ns = mesh.get_editor_property("nanite_settings")
    body = mesh.get_editor_property("body_setup")
    return dict(slots=[(str(s.get_editor_property("material_slot_name")), s.get_editor_property("material_interface")) for s in mesh.get_editor_property("static_materials")],
                nanite=ns.get_editor_property("enabled"), residency=ns.get_editor_property("target_minimum_residency_in_kb"),
                trace=body.get_editor_property("collision_trace_flag") if body else None)


def main():
    items = json.loads(Path(os.environ.get("JINNISTAN_REMARK_LIST", str(REPO / "build" / "map" / "remark_import.json"))).read_text())
    done, problems = 0, []
    for k, it in enumerate(items):
        want = it["asset"]
        mesh = EAL.load_asset(want)
        if not isinstance(mesh, unreal.StaticMesh):
            problems.append(f"{want}: not found before import")
            continue
        before = state(mesh)
        new = iw.import_mesh(REPO / it["glb"], it["folder"], Path(it["glb"]).stem)
        if not new or new.get_path_name().split(".")[0] != want:
            problems.append(f"{want}: imported to {new.get_path_name() if new else None}")
            continue
        mats = dict(before["slots"])
        for i, s in enumerate(new.get_editor_property("static_materials")):
            slot = str(s.get_editor_property("material_slot_name"))
            m = mats.get(slot) or (MARKING if slot.lower() == "marking" else None)
            if m is None:
                problems.append(f"{want}: new slot '{slot}' without a material")
            else:
                new.set_material(i, m)
        ns = new.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", before["nanite"])
        ns.set_editor_property("target_minimum_residency_in_kb", before["residency"])
        sub.set_nanite_settings(new, ns, apply_changes=True)
        body = new.get_editor_property("body_setup")
        if body and before["trace"] is not None:
            body.set_editor_property("collision_trace_flag", before["trace"])
        EAL.save_loaded_asset(new)
        after = state(new)
        if [n for n, _ in after["slots"]] != [n for n, _ in before["slots"]]:
            problems.append(f"{want}: slots {[n for n, _ in before['slots']]} -> {[n for n, _ in after['slots']]}")
        elif any((a.get_path_name() if a else None) != (b.get_path_name() if b else None) for (_, a), (_, b) in zip(after["slots"], before["slots"])):
            problems.append(f"{want}: materials changed")
        if (after["nanite"], after["residency"], after["trace"]) != (before["nanite"], before["residency"], before["trace"]):
            problems.append(f"{want}: settings {before['nanite'], before['residency']} -> {after['nanite'], after['residency']}")
        try:
            tris = new.get_static_mesh_description(0).get_triangle_count()   # source mesh (Nanite meshes report the fallback otherwise)
        except Exception:
            tris = new.get_num_triangles(0)
        if tris != it["tris"]:
            problems.append(f"{want}: {tris} triangles, file has {it['tris']}")
        done += 1
        if k % 25 == 0:
            log(f"{k}/{len(items)}")
            unreal.SystemLibrary.collect_garbage()
    log(f"RE-IMPORTED {done}/{len(items)}, {len(problems)} problems" + (": " + " | ".join(problems[:8]) if problems else ""))
    log("ALL DONE")


main()
