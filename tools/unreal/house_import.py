"""Import the city houses as NEW assets (touches no level, changes no existing mesh):
  /Game/Jinnistan/Hero/Textures + Materials   T_Hero_h*, MI_Hero_htile / hbrick / hstack / hfloor (children of M_Hero)
  /Game/Jinnistan/City/Houses/Meshes          the house library actually used (build/city/houses/lib, place.json)
  /Game/Jinnistan/City/Houses/Chunks          map chunk copies minus the replaced buildings (build/city/houses/chunks)
Sets the instancing + Nanite usage flags on the parent materials the houses use (a packaged game cannot add them).
Run headless: tools/unreal/check/headless.sh "$PWD/tools/unreal/house_import.py" house_import"""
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
HERO = f"{iw.GAME_ROOT}/Hero"
HOUSES = f"{iw.GAME_ROOT}/City/Houses"
H = REPO / "build" / "city" / "houses"
TSRC = REPO / "assets" / "staging" / "hero" / "tex"
NEW = {"htile": (2.0, .4), "hbrick": (1.6, .5), "hstack": (1.2, .4), "hfloor": (1.2, .5)}     # tile metres, dirt
errors = []
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)


def chunk_materials():
    """same table as tools/unreal/city_import.py (that module runs its import on load, so it is not imported here)"""
    M = f"{iw.GAME_ROOT}/Materials"
    m = {s: EAL.load_asset(f"{M}/Instances/MI_{s.capitalize()}") for s in
         ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel", "marking", "wire", "prop")}
    m["roof"] = m["trim"] = m["concrete"]
    m["metal"] = m["lamp"] = m["prop"]
    m["facade"] = EAL.load_asset(f"{M}/M_Facade")
    miss = [k for k, v in m.items() if not v]
    if miss:
        raise RuntimeError(f"missing chunk materials {miss}")
    return m


def bring(path, dest, tbl, nanite=True):
    """as city_import.bring: fresh import into dest/<stem>, materials per slot, complex collision, Nanite"""
    if EAL.does_directory_exist(f"{dest}/{path.stem}"):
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
    iw.complex_collision(mesh)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    EAL.save_loaded_asset(mesh)
    return mesh


def log(m):
    unreal.log(f"[house-import] {m}")


def tex(fname, kind):
    name = "T_Hero_" + Path(fname).stem
    iw.import_file(TSRC / fname, f"{HERO}/Textures", name)
    t = EAL.load_asset(f"{HERO}/Textures/{name}")
    if kind in ("n", "m"):
        t.set_editor_property("srgb", False)
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if kind == "n" else unreal.TextureCompressionSettings.TC_MASKS)
    if kind == "m":
        t.set_editor_property("max_texture_size", 1024)
    EAL.save_loaded_asset(t)
    return t


def new_instances():
    parent = EAL.load_asset(f"{HERO}/Materials/M_Hero")
    ref = EAL.load_asset(f"{HERO}/Materials/MI_Hero_cslab")              # copy the scalar layout of an existing set
    out = {}
    for s, (tile, dirt) in NEW.items():
        path = f"{HERO}/Materials/MI_Hero_{s}"
        inst = EAL.load_asset(path) if EAL.does_asset_exist(path) else iw.ASSET_TOOLS.create_asset(f"MI_Hero_{s}", f"{HERO}/Materials", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
        MEL.set_material_instance_parent(inst, parent)
        for k, kind, f in (("C", "c", f"{s}_c.jpg"), ("N", "n", f"{s}_n.jpg"), ("M", "m", f"{s}_m.png")):
            MEL.set_material_instance_texture_parameter_value(inst, k, tex(f, kind))
        for pn in ("TexA", "TexSU", "TexSV"):
            MEL.set_material_instance_scalar_parameter_value(inst, pn, MEL.get_material_instance_scalar_parameter_value(ref, pn) if ref else 1.0)
        MEL.set_material_instance_scalar_parameter_value(inst, "TileMetres", tile)
        MEL.set_material_instance_scalar_parameter_value(inst, "DirtK", dirt)
        MEL.update_material_instance(inst)
        EAL.save_loaded_asset(inst)
        out[s] = inst
    return out


def table(new):
    M = f"{HERO}/Materials"
    t = {s: EAL.load_asset(f"{M}/MI_Hero_{s}") for s in ("ccream", "cgrey", "cjaali", "concrete", "cslab", "cwhite", "cwhite2", "cwood", "dust",
                                                          "fabric", "metal", "paint", "plaster", "plasterold", "roof", "slabs", "wood")}
    for k, n in (("glass", "M_HeroGlass"), ("plastic", "M_HeroGloss"), ("glow", "M_HeroGlow"), ("solar", "M_HeroSolar"), ("decal", "M_HeroDecal"),
                 ("conoc", "M_HeroConoc"), ("bougain", "M_HeroBougain")):
        t[k] = EAL.load_asset(f"{M}/{n}")
    t["lawn"] = EAL.load_asset(f"{iw.GAME_ROOT}/Materials/Instances/MI_Grass")
    t.update(new)
    miss = [k for k, v in t.items() if not v]
    if miss:
        raise RuntimeError(f"missing materials {miss}")
    return t


def usage_flags(t):
    """parents of every house material: instancing + Nanite usage switched on and saved"""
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


def main():
    P = json.loads((H / "place.json").read_text())
    used = sorted({i[0] for i in P["items"]})
    lib = json.loads((H / "lib" / "lib.json").read_text())
    t = table(new_instances())
    usage_flags(t)
    log(f"materials ready: {len(t)}")
    n = 0
    for k, name in enumerate(used):
        mesh = bring(H / "lib" / f"{name}.glb", f"{HOUSES}/Meshes", t, nanite=True)
        if mesh:
            n += 1
        if k % 20 == 0:
            log(f"houses {k}/{len(used)}")
            unreal.SystemLibrary.collect_garbage()
    log(f"HOUSES {n}/{len(used)} imported")
    cm = chunk_materials()
    files = sorted((H / "chunks").glob("*_house.glb"))
    c = 0
    for k, f in enumerate(files):
        mesh = bring(f, f"{HOUSES}/Chunks", cm, nanite=True)
        if mesh:
            c += 1
        if k % 20 == 0:
            log(f"chunks {k}/{len(files)}")
            EAL.save_directory(f"{HOUSES}/Chunks", only_if_is_dirty=True, recursive=True)
            unreal.SystemLibrary.collect_garbage()
    log(f"CHUNKS {c}/{len(files)} imported")
    EAL.save_directory(HOUSES, only_if_is_dirty=True, recursive=True)
    errs = errors
    log(f"ALL DONE, {len(errs)} errors" + (": " + " | ".join(errs[:10]) if errs else ""))


main()
