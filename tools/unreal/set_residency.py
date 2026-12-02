"""Lower the Nanite minimum residency of every mesh in the given hero folders (big districts must not pin their whole
geometry in the streaming pool: 154 meshes x 16 MB crashed the editor render). Env JINNISTAN_STREETS=a,b  JINNISTAN_RESIDENCY=kb"""
import os
import unreal
EAL = unreal.EditorAssetLibrary
sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
kb = int(os.environ.get("JINNISTAN_RESIDENCY", 0))
for st in os.environ.get("JINNISTAN_STREETS", "dha_district").split(","):
    n = 0
    for p in EAL.list_assets(f"/Game/Jinnistan/Hero/{st}", recursive=True, include_folder=False):
        a = EAL.load_asset(p)
        if isinstance(a, unreal.StaticMesh):
            ns = a.get_editor_property("nanite_settings")
            if ns.get_editor_property("enabled") and ns.get_editor_property("target_minimum_residency_in_kb") != kb:
                ns.set_editor_property("target_minimum_residency_in_kb", kb)
                sub.set_nanite_settings(a, ns, apply_changes=True)
                EAL.save_loaded_asset(a); n += 1
    unreal.log(f"[residency] {st}: {n} meshes -> {kb} KB")
