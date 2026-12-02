"""Put an area (build/hero/<JINNISTAN_STREET>) into the OPEN level, driven only by its layout.json: mesh prefix,
no_collision, proxy_prefix (only those feed Lumen distance fields), instances (trees / palms), remove_setpieces.
Works for any street or district (Kiro's review point 1). Does not touch the light (look() stays in hero_place.py).
Saves only when JINNISTAN_SAVE=1 (after the owner approves the renders)."""
import json
import os
from pathlib import Path

import unreal

REPO = Path(os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan"))
STREET = os.environ.get("JINNISTAN_STREET", "dha_district")
EAL = unreal.EditorAssetLibrary
GAME = "/Game/Jinnistan"
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
INST = {"TR_Neem_A": f"{GAME}/Hero/vegetation/TR_Neem_A/StaticMeshes/TR_Neem_A", "TR_Neem_B": f"{GAME}/Hero/vegetation/TR_Neem_B/StaticMeshes/TR_Neem_B",
        "NT_Palm": f"{GAME}/Hero/nature/Plants/NT_Palm/StaticMeshes/NT_Palm", "SM_StreetLight": f"{GAME}/Props/SM_StreetLight/StaticMeshes/SM_StreetLight"}


def log(m):
    unreal.log(f"[district-place] {m}")


def inside(poly, x, y):
    r, j = False, len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            r = not r
        j = i
    return r


def place():
    L = json.loads((REPO / "build/hero" / STREET / "layout.json").read_text())
    sp = REPO / "build/hero" / STREET / "strip/strip.json"
    strip = json.loads(sp.read_text()) if sp.exists() else []
    O, corr = L["origin"], L["corridor"]
    nocol, proxy = set(L.get("no_collision", [])), L.get("proxy_prefix", "\0")
    xs = [p[0] for p in corr]; ys = [p[1] for p in corr]
    bx = (min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 10)
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    tag = f"HERO_{STREET}_"
    for lbl, a in list(actors.items()):                       # re-running replaces the previous placement
        if lbl.startswith(tag) or lbl in L.get("remove_setpieces", []):
            eas.destroy_actor(a)
    swapped = 0
    for s in strip:
        nm = f"{s['name']}_{STREET}"
        mesh = EAL.load_asset(f"{GAME}/Hero/{STREET}/Strip/{nm}/StaticMeshes/{nm}")
        a = actors.get(s["name"])
        if a and mesh:
            sc = a.get_component_by_class(unreal.StaticMeshComponent)
            a.modify(); sc.modify(); sc.set_editor_property("static_mesh", mesh); swapped += 1
    removed = 0
    for lbl, a in actors.items():                            # map trees, tanks, lamps... under the new area
        if not lbl.startswith("Props_"):
            continue
        for comp in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            kill = []
            for i in range(comp.get_instance_count()):
                r = comp.get_instance_transform(i, True)
                t = r[1] if isinstance(r, tuple) else r
                x, y = t.translation.x / 100, t.translation.y / 100
                if bx[0] < x < bx[2] and bx[1] < y < bx[3] and inside(corr, x, y):
                    kill.append(i)
            if kill:
                a.modify(); comp.modify(); comp.remove_instances(kill); removed += len(kill)
    n = 0
    for name in L["meshes"]:
        mesh = EAL.load_asset(f"{GAME}/Hero/{STREET}/{name}/StaticMeshes/{name}")
        if not mesh:
            continue
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(O[0] * 100, O[1] * 100, 0))
        a.set_actor_label(tag + name)
        a.set_folder_path(f"Jinnistan/Hero/{STREET}")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        if name in nocol:
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        if not name.startswith(proxy):
            c.set_editor_property("affect_distance_field_lighting", False)
        else:
            c.set_editor_property("visible", False)              # proxies only feed Lumen, never seen
            c.set_editor_property("affect_distance_field_lighting", True)
        n += 1
    k = 0
    for i, it in enumerate(L.get("instances", [])):
        stem = Path(it["glb"]).stem
        cand = [INST[stem]] if stem in INST else [f"{GAME}/Hero/props/{n_}/StaticMeshes/{n_}" for n_ in (stem, stem.replace("-", "_"))]
        mesh = next((EAL.load_asset(c_) for c_ in cand if EAL.does_asset_exist(c_)), None)
        if not mesh:
            continue
        a = eas.spawn_actor_from_object(mesh, unreal.Vector(it["e"] * 100, it["s"] * 100, it.get("y", 0) * 100))
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=it.get("yaw", 0)), False)
        sc = it.get("scale", 1)
        a.set_actor_scale3d(unreal.Vector(sc, sc, sc))
        a.set_actor_label(f"{tag}t{i:04d}_{stem}")
        a.set_folder_path(f"Jinnistan/Hero/{STREET}/Plants")
        c = a.get_component_by_class(unreal.StaticMeshComponent)
        c.set_editor_property("affect_distance_field_lighting", False)
        k += 1
    log(f"{swapped}/{len(strip)} chunks swapped, {removed} map instances removed, {n} meshes, {k} plants placed")


if __name__ == "__main__" or os.environ.get("JINNISTAN_PLACE_NOW") == "1":
    place()
    if os.environ.get("JINNISTAN_SAVE") == "1":
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_all_dirty_levels()
        log("saved")
