"""Import the Karachi thorn forest (tools/city/forest_prep.py, Poly Haven CC0 scans) as NEW assets, touches no level:
  /Game/Jinnistan/City/Forest/Textures   diffuse / ARM / normal (OpenGL, green flipped) / alpha of every scan
  /Game/Jinnistan/City/Forest/Materials  M_FR_<source material>: bark & rock opaque; leaves masked, two-sided, world-space
                                          vertex normal (the project rule for two-sided foliage, else leaves go black)
  /Game/Jinnistan/City/Forest/Meshes     FR_* (Nanite for trees, shrubs, rocks, logs, deadwood; grass / dry bushes
                                          without Nanite and with automatic LODs: they are culled at 100-150 m)
  /Game/Jinnistan/City/Forest/Ground     dusty-earth overlays per chunk (MI_Hero_dust)
Run headless: tools/unreal/check/headless.sh "$PWD/tools/unreal/forest_import.py" forest_import"""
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
EAL, MEL, MP = iw.EAL, iw.MEL, unreal.MaterialProperty
R = f"{iw.GAME_ROOT}/City/Forest"
F = REPO / "build" / "city" / "forest"
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
NO_NANITE = ("FR_drygrass", "FR_dryshrub")
CAPSULE = ("FR_kikar", "FR_mesquite", "FR_neem")
COMPLEX = ("FR_rock", "FR_log")
errors = []


def log(m):
    unreal.log(f"[forest-import] {m}")


TEX = {}


def tex(rel, kind):
    if not rel:
        return None
    if rel in TEX:
        return TEX[rel]
    name = "T_FR_" + Path(rel).stem.replace("-", "_")
    iw.import_file(REPO / rel, f"{R}/Textures", name)
    t = EAL.load_asset(f"{R}/Textures/{name}")
    if t is None:
        errors.append(f"texture {rel}")
        return None
    if kind != "c":
        t.set_editor_property("srgb", False)
    if kind == "n":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("flip_green_channel", True)           # Poly Haven normals are OpenGL
    elif kind in ("m", "a"):
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS if kind == "m" else unreal.TextureCompressionSettings.TC_GRAYSCALE)
    t.set_editor_property("max_texture_size", 2048 if kind in ("c", "a") else 1024)
    EAL.save_loaded_asset(t)
    TEX[rel] = t
    return t


def material(name, spec):
    leaf = bool(spec.get("alpha"))
    mat = iw.new_material(f"M_FR_{name}", f"{R}/Materials")
    for k, v in (("used_with_nanite", True), ("used_with_instanced_static_meshes", True), ("two_sided", leaf)):
        mat.set_editor_property(k, v)
    if leaf:
        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        mat.set_editor_property("opacity_mask_clip_value", 0.4)
        mat.set_editor_property("tangent_space_normal", False)
        try:
            mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        except Exception as e:
            errors.append(f"foliage shading {name}: {e}")
    X = lambda cls, x, y, **k: iw.expr(mat, cls, x, y, **k)
    c = X(unreal.MaterialExpressionTextureSample, -800, -100, texture=tex(spec["diff"], "c"))
    tint = X(unreal.MaterialExpressionConstant3Vector, -800, 150, constant=unreal.LinearColor(*spec["tint"], 1))
    mu = X(unreal.MaterialExpressionMultiply, -500, -50)
    MEL.connect_material_expressions(c, "RGB", mu, "A"); MEL.connect_material_expressions(tint, "", mu, "B")
    MEL.connect_material_property(mu, "", MP.MP_BASE_COLOR)
    arm = tex(spec.get("arm"), "m")
    if arm:
        a = X(unreal.MaterialExpressionTextureSample, -800, 300, texture=arm, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        MEL.connect_material_property(a, "G", MP.MP_ROUGHNESS)
        if not leaf:
            MEL.connect_material_property(a, "R", MP.MP_AMBIENT_OCCLUSION)
    else:
        MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -500, 300, r=.85), "", MP.MP_ROUGHNESS)
    if leaf:
        al = X(unreal.MaterialExpressionTextureSample, -800, 500, texture=tex(spec["alpha"], "a"), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE)
        MEL.connect_material_property(al, "R", MP.MP_OPACITY_MASK)
        MEL.connect_material_property(X(unreal.MaterialExpressionVertexNormalWS, -500, 700), "", MP.MP_NORMAL)
        sss = X(unreal.MaterialExpressionMultiply, -500, 850, const_b=0.45)              # light through the leaves
        MEL.connect_material_expressions(mu, "", sss, "A")
        MEL.connect_material_property(sss, "", MP.MP_SUBSURFACE_COLOR)
        MEL.connect_material_property(X(unreal.MaterialExpressionConstant, -500, 950, r=.25), "", MP.MP_SPECULAR)
    else:
        n = tex(spec.get("nor"), "n")
        if n:
            nn = X(unreal.MaterialExpressionTextureSample, -800, 700, texture=n, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            MEL.connect_material_property(nn, "RGB", MP.MP_NORMAL)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def bring(path, dest, mats, nanite):
    if EAL.does_directory_exist(f"{dest}/{path.stem}"):
        EAL.delete_directory(f"{dest}/{path.stem}")
    mesh = iw.import_mesh(path, f"{dest}/{path.stem}", path.stem)
    if not mesh:
        errors.append(f"not imported {path.name}")
        return None
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name"))
        m = mats.get(slot) or mats.get(slot.lower()) or next((v for k, v in mats.items() if k.lower() == slot.lower()), None)
        if m is None:
            errors.append(f"{path.stem}: no material for slot {slot}")
        else:
            mesh.set_material(i, m)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)
    sub.set_nanite_settings(mesh, ns, apply_changes=True)
    return mesh


def lods(mesh):
    opt = unreal.EditorScriptingMeshReductionOptions()
    opt.set_editor_property("reduction_settings", [unreal.EditorScriptingMeshReductionSettings(1.0, 1.0),
                                                   unreal.EditorScriptingMeshReductionSettings(.4, .3),
                                                   unreal.EditorScriptingMeshReductionSettings(.15, .1)])
    sub.set_lods(mesh, opt)


def reimport(mats):
    done = 0
    for f in sorted((F / "meshes").glob("FR_*.glb")):
        want = f"{R}/Meshes/{f.stem}/{f.stem}/StaticMeshes/{f.stem}"
        old = EAL.load_asset(want)
        if not isinstance(old, unreal.StaticMesh):
            errors.append(f"{f.stem}: not in Content")
            continue
        nan = old.get_editor_property("nanite_settings").get_editor_property("enabled")
        new = iw.import_mesh(f, f"{R}/Meshes/{f.stem}", f.stem)
        if not new or new.get_path_name().split(".")[0] != want:
            errors.append(f"{f.stem}: imported to {new.get_path_name() if new else None}")
            continue
        for i, sm in enumerate(new.get_editor_property("static_materials")):
            slot = str(sm.get_editor_property("material_slot_name"))
            m = mats.get(slot) or next((v for k, v in mats.items() if k.lower() == slot.lower()), None)
            if m is None:
                errors.append(f"{f.stem}: slot {slot}")
            else:
                new.set_material(i, m)
        ns = new.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", nan)
        sub.set_nanite_settings(new, ns, apply_changes=True)
        try:
            sub.remove_collisions(new)
            if f.stem.startswith(CAPSULE):
                sub.add_simple_collisions(new, unreal.ScriptingCollisionShapeType.CAPSULE)
            elif f.stem.startswith(COMPLEX):
                iw.complex_collision(new)
            if not nan:
                lods(new)
        except Exception as e:
            errors.append(f"{f.stem}: {e}")
        EAL.save_loaded_asset(new)
        done += 1
        unreal.SystemLibrary.collect_garbage()
    log(f"RE-IMPORTED {done} forest meshes in place")


def main():
    specs = json.loads((F / "materials.json").read_text())
    mats = {name: material(name, s) for name, s in specs.items()}
    log(f"{len(mats)} materials, {len(TEX)} textures")
    if os.environ.get("JINNISTAN_FOREST_ONLY") == "reimport":         # placed in the level: same asset paths, settings kept
        reimport(mats)
        EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
        log(f"ALL DONE (re-import), {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))
        return
    if os.environ.get("JINNISTAN_FOREST_ONLY") == "materials":        # meshes are placed in the level: rebuild materials in place only
        EAL.save_directory(f"{R}/Materials", only_if_is_dirty=True, recursive=True)
        log(f"ALL DONE (materials only), {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))
        return
    for k, f in enumerate(sorted((F / "meshes").glob("FR_*.glb"))):
        nan = not f.stem.startswith(NO_NANITE)
        mesh = bring(f, f"{R}/Meshes", mats, nan)
        if mesh is None:
            continue
        try:
            sub.remove_collisions(mesh)
            if f.stem.startswith(CAPSULE):
                sub.add_simple_collisions(mesh, unreal.ScriptingCollisionShapeType.CAPSULE)
            elif f.stem.startswith(COMPLEX):
                iw.complex_collision(mesh)
        except Exception as e:
            errors.append(f"collision {f.stem}: {e}")
        if not nan:                                              # small, many, close to the camera: LODs instead of Nanite
            try:
                opt = unreal.EditorScriptingMeshReductionOptions()
                opt.set_editor_property("reduction_settings", [unreal.EditorScriptingMeshReductionSettings(1.0, 1.0),
                                                               unreal.EditorScriptingMeshReductionSettings(.4, .3),
                                                               unreal.EditorScriptingMeshReductionSettings(.15, .1)])
                sub.set_lods(mesh, opt)
            except Exception as e:
                errors.append(f"lods {f.stem}: {e}")
        EAL.save_loaded_asset(mesh)
        if k % 8 == 0:
            log(f"meshes {k}")
            unreal.SystemLibrary.collect_garbage()
    dust = EAL.load_asset(f"{iw.GAME_ROOT}/Hero/Materials/MI_Hero_dust")
    base = dust.get_base_material() if dust else None
    if base and not base.get_editor_property("used_with_nanite"):
        base.set_editor_property("used_with_nanite", True); MEL.recompile_material(base); EAL.save_loaded_asset(base)
    g = 0
    for f in sorted((F / "ground").glob("*_forest.glb")):
        mesh = bring(f, f"{R}/Ground", {"dust": dust}, True)
        if mesh:
            sub.remove_collisions(mesh)
            EAL.save_loaded_asset(mesh)
            g += 1
    log(f"ground overlays {g}")
    EAL.save_directory(R, only_if_is_dirty=True, recursive=True)
    log(f"ALL DONE, {len(errors)} errors" + (": " + " | ".join(errors[:12]) if errors else ""))


main()
