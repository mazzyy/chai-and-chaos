import json, sys, unreal
sys.dont_write_bytecode = True
REPO = "/Users/soomro/Desktop/Projects/GTA Pakistan"; sys.path.insert(0, REPO + "/tools/unreal")
import hero_place
WPL = unreal.WorldPartitionBlueprintLibrary; eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
def log(m): unreal.log(f"[hero-verify] {m}")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
lab = [str(d.get_editor_property("label")) for d in r]
log(f"actors {len(r)} hero {sum(l.startswith('HERO_') for l in lab)} setpieces {[l for l in lab if l.startswith(('SetPiece','Landmark','Hero_')) and 'tree' not in l]} chunks {sum(l.startswith('SM_Chunk') for l in lab)} props {sum(l.startswith('Props_') for l in lab)}")
log(f"extras in level {sum('_x' in l for l in lab if l.startswith('HERO_'))} {sorted({l.split('_',4)[-1] for l in lab if l.startswith('HERO_') and '_x' in l})}")
L = json.load(open(f"{REPO}/build/hero/burns_road/layout.json"))
WPL.load_actors([d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")).startswith(("SM_Chunk", "Props_", "HERO_", "SM_Signs_m502"))])
left = tot = df = 0
NAT = {}
for a in eas.get_all_level_actors():
    l = a.get_actor_label()
    if l.startswith("Props_"):
        for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            for i in range(c.get_instance_count()):
                t = c.get_instance_transform(i, True); t = t[1] if isinstance(t, tuple) else t; tot += 1
                x, y = t.translation.x / 100, t.translation.y / 100
                if -3100 < x < -2700 and -1950 < y < -1400 and (hero_place.inside(L["corridor"], x, y) or any(hero_place.inside(p, x, y) for p in L["clear"])): left += 1
        for c in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            n_ = c.get_name(); key = next((q for q in ("Trees", "Bushes", "Grass", "Palms") if n_.startswith(q)), None)
            if key: NAT.setdefault(key, {}); nm = (c.static_mesh.get_name() if c.static_mesh else None, str(c.get_collision_enabled()).split(".")[-1].split(":")[0]); NAT[key][nm] = NAT[key].get(nm, 0) + c.get_instance_count()
    elif l.startswith("SM_Chunk"):
        c = a.get_component_by_class(unreal.StaticMeshComponent); df += bool(c.get_editor_property("affect_distance_field_lighting"))
        if "502_142" in l and l.endswith(("1420", "1421")): log(f"{l} -> {c.static_mesh.get_path_name()}")
    elif l.startswith("SM_Signs_m502_142"): log(f"{l} -> {a.get_component_by_class(unreal.StaticMeshComponent).static_mesh.get_name()}")
    elif l == "PostProcess": s = a.get_editor_property("settings"); log(f"sat {s.color_saturation} bias {s.auto_exposure_bias}")
log(f"nature: {NAT}")
log(f"towers {[l for l in lab if l.startswith('TOWER_')]}")
log(f"instances {tot}, left under the street {left}, chunks still with old lighting {df}")
