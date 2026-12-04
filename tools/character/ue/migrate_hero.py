"""Copy the built hero (BP_MH_Hero + its meshes, grooms, textures) and his outfit from the JinnCharacter
workshop into the live game project, with every /Game dependency. Runs inside the JinnCharacter editor:

    run_editor.sh tools/character/ue/migrate_hero.py
    env JC_MIGRATE_DRY=1   only write the dependency report

Writes OUT/migrate_report.json: the packages copied and the dependencies that live in plugins or the
engine (those are not copied; the game project needs those plugins enabled).
"""
import json, os, time
import unreal

OUT = "/Volumes/CrucialSSD/ue_scratch/jc/out"
DEST = os.path.expanduser("~/UnrealBuild/Jinnistan/Content")
ROOTS = ["/Game/Hero/Unpacked/MH_Hero/BP_MH_Hero"]
OUTFIT_DIR = "/Game/Hero/Outfit"
rep = {"t0": time.time(), "log": []}


def log(msg, **kw):
    rep["log"].append(f"{time.time() - rep['t0']:.0f}s {msg}")
    rep.update(kw)
    unreal.log(f"[jc-migrate] {msg}")
    with open(os.path.join(OUT, "migrate_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=str)


def main():
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    ar.search_all_assets(True)
    roots = list(ROOTS) + sorted({str(a.package_name) for a in ar.get_assets_by_path(OUTFIT_DIR, recursive=True)})
    log(f"roots: {roots}")
    opt = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True,
                                                include_searchable_names=False, include_soft_management_references=False,
                                                include_hard_management_references=False)
    seen, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for d in ar.get_dependencies(p, opt) or []:
            d = str(d)
            if d not in seen and not d.startswith("/Script/"):
                todo.append(d)
    by_mount = {}
    for p in sorted(seen):
        by_mount.setdefault(p.split("/")[1], []).append(p)
    log("dependencies by mount: " + ", ".join(f"{k}={len(v)}" for k, v in by_mount.items()),
        deps={k: (v if k != "Game" else len(v)) for k, v in by_mount.items()}, game_packages=by_mount.get("Game", []))
    if os.environ.get("JC_MIGRATE_DRY"):
        return
    mo = unreal.MigrationOptions()
    mo.set_editor_property("asset_conflict", unreal.AssetMigrationConflict.SKIP)
    mo.set_editor_property("prompt", False)
    unreal.AssetToolsHelpers.get_asset_tools().migrate_packages([unreal.Name(p) for p in roots], DEST, mo)
    copied = [p for p in by_mount.get("Game", [])
              if os.path.exists(os.path.join(DEST, p[len("/Game/"):] + ".uasset"))]
    log(f"migrated: {len(copied)} of {len(by_mount.get('Game', []))} /Game packages now in the game project",
        missing=[p for p in by_mount.get("Game", []) if p not in copied])


tick = {"n": 0, "h": None, "done": False}


def on_tick(dt):
    tick["n"] += 1
    if tick["done"] or tick["n"] < 60:
        return
    tick["done"] = True
    unreal.unregister_slate_post_tick_callback(tick["h"])
    try:
        main()
    except Exception as e:
        import traceback
        log(f"ERROR {e!r}", trace=traceback.format_exc())
    log("done")
    unreal.SystemLibrary.quit_editor()


tick["h"] = unreal.register_slate_post_tick_callback(on_tick)
