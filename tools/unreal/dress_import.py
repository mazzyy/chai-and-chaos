"""Import the street-dressing layer (tools/city/dress_*.py, docs/city-roads-roadmap.md) as NEW assets; touches no level:
  /Game/Jinnistan/City/Dress/Meshes    DK_* kit pieces (manholes, breakers, Jersey barriers, signals, signs, shelters,
                                       billboards, poles, boundary walls + piers, gates, huts, sheds, rubble, litter)
  /Game/Jinnistan/City/Dress/Overlay   one flat overlay mesh per map chunk and layer (road: patches, cracks, potholes,
                                       dust, zebras, kerb paint, cables; plot: yards, drives, dirt)
Kit slots use the hero set (MI_Hero_*), 'skin' = MI_City_skin (wall colour per instance), signs = M_Signs (shop-sign
atlas); overlays use the map chunk materials (vertex-tinted MI_Asphalt / MI_Dirt / ...). Sets the instancing + Nanite
usage flags on every parent material used (a packaged game cannot add them).
  tools/unreal/check/headless.sh "$PWD/tools/unreal/dress_import.py" dress_import      (DRESS_ONLY=kit|overlay, DRESS_FRESH=0)"""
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
EAL, MEL = iw.EAL, iw.MEL
G = iw.GAME_ROOT
DEST = f"{G}/City/Dress"
D = REPO / "build" / "city" / "dress"
ONLY = os.environ.get("DRESS_ONLY", "")
FRESH = os.environ.get("DRESS_FRESH", "1") != "0"           # 0: re-import over the placed assets (keeps the level's references)
errors = []
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def log(m):
    unreal.log(f"[dress-import] {m}")


def kit_table():
    H = f"{G}/Hero/Materials"
    t = {s: EAL.load_asset(f"{H}/MI_Hero_{s}") for s in ("metal", "concrete", "fabric", "wood", "plasterold")}
    for k, p in (("plastic", f"{H}/M_HeroGloss"), ("glass", f"{H}/M_HeroGlass"), ("wire", f"{H}/M_HeroWire"),
                 ("skin", f"{G}/City/Materials/MI_City_skin"), ("marking", f"{G}/Materials/Instances/MI_Marking"),
                 ("signs", f"{G}/Materials/M_Signs")):
        t[k] = EAL.load_asset(p)
    return t


def overlay_table():
    """the map chunk table (as tools/unreal/city_import.py, which runs its import on load and is not imported here)"""
    M = f"{G}/Materials"
    t = {s: EAL.load_asset(f"{M}/Instances/MI_{s.capitalize()}") for s in
         ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
    t["roof"] = t["trim"] = t["concrete"]
    t["metal"] = t["lamp"] = t["prop"]
    return t


def usage_flags(t):
    seen, n = set(), 0
    for m in t.values():
        base = m.get_base_material() if hasattr(m, "get_base_material") else m
        if base is None or base.get_path_name() in seen:
            continue
        seen.add(base.get_path_name())
        changed = False
        for k in ("used_with_instanced_static_meshes", "used_with_nanite"):
            if not base.get_editor_property(k):
                base.set_editor_property(k, True)
                changed = True
        if changed:
            MEL.recompile_material(base)
            EAL.save_loaded_asset(base)
            n += 1
    log(f"usage flags set on {n} of {len(seen)} parent materials")


def bring(path, dest, tbl, collision):
    if FRESH and EAL.does_directory_exist(f"{dest}/{path.stem}"):
        EAL.delete_directory(f"{dest}/{path.stem}")
    mesh = iw.import_mesh(path, f"{dest}/{path.stem}", path.stem)
    if not mesh:
        errors.append(f"not imported: {path.name}")
        return None
    bad = []
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name")).lower()
        mat = tbl.get(slot)
        if mat is None:
            bad.append(slot)
        else:
            mesh.set_material(i, mat)
    if bad:
        errors.append(f"{path.stem}: no material for slots {bad}")
    if collision:
        iw.complex_collision(mesh)
    else:
        try:
            sub.remove_collisions(mesh)
        except Exception:
            pass
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    EAL.save_loaded_asset(mesh)
    return mesh


def main():
    kt, ot = kit_table(), overlay_table()
    miss = [k for k, v in {**kt, **{f"o:{k}": v for k, v in ot.items()}}.items() if not v]
    if miss:
        raise RuntimeError(f"missing materials {miss}")
    usage_flags({**kt, **{f"o:{k}": v for k, v in ot.items()}})
    if ONLY != "overlay":
        n = 0
        for f in sorted((D / "meshes").glob("DK_*.glb")):
            if bring(f, f"{DEST}/Meshes", kt, collision=True):
                n += 1
        log(f"KIT {n} imported")
    if ONLY != "kit":
        files = sorted((D / "overlay").glob("*.glb"))
        n = 0
        for k, f in enumerate(files):
            if bring(f, f"{DEST}/Overlay", ot, collision=False):
                n += 1
            if k % 25 == 0:
                log(f"overlay {k}/{len(files)}")
                EAL.save_directory(f"{DEST}/Overlay", only_if_is_dirty=True, recursive=True)
                unreal.SystemLibrary.collect_garbage()
        log(f"OVERLAY {n}/{len(files)} imported")
    EAL.save_directory(DEST, only_if_is_dirty=True, recursive=True)
    log(f"ALL DONE, {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))


main()
