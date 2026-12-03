"""Place the hero flyover groups (and their rebuilt front-row houses) into L_KarachiCity and SAVE.
Run headless after the owner approved: JINNISTAN_GROUPS=clifton,mazar,airport"""
import json, os, sys
import unreal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("JINNISTAN_REPO", "/Users/soomro/Desktop/Projects/GTA Pakistan")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Jinnistan/Maps/L_KarachiCity")
WPL = unreal.WorldPartitionBlueprintLibrary
import importlib, district_place


def load_strip_chunks(st):
    """every map chunk this street swaps (some lie far from its corridor, e.g. the sea fix) must be loaded"""
    sp = f"{REPO}/build/hero/{st}/strip/strip.json"
    if not os.path.exists(sp):
        return
    names = {s_["name"] for s_ in json.load(open(sp))}
    r = WPL.get_actor_descs(); r = r[1] if isinstance(r, tuple) else r
    g = [d.get_editor_property("guid") for d in r if str(d.get_editor_property("label")) in names]
    WPL.load_actors(g)
    unreal.log(f"[fly-commit] {st}: loaded {len(g)} of {len(names)} chunks to swap")
for g in os.environ.get("JINNISTAN_GROUPS", "clifton,mazar,airport").split(","):
    st = f"flyovers_{g}"
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    xs = [p[0] for c in L["corridors"] for p in c]; ys = [p[1] for c in L["corridors"] for p in c]
    b = unreal.Box(unreal.Vector((min(xs) - 300) * 100, (min(ys) - 300) * 100, -500000), unreal.Vector((max(xs) + 300) * 100, (max(ys) + 300) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
    load_strip_chunks(st)
    os.environ["JINNISTAN_STREET"] = st
    importlib.reload(district_place)
    district_place.place()
    unreal.log(f"[fly-commit] placed {st}")
# Clifton work the owner asked to see in game: DHA district, Dolmen mall, Teen Talwar, Do Talwar
for st in os.environ.get("JINNISTAN_EXTRA", "dha_district,clifton_mall,teen_talwar,do_talwar").split(","):
    if not st:
        continue
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    co = L.get("corridors") or [L["corridor"]]
    xs = [p[0] for c in co for p in c] + [q[0] for p_ in L.get("originals", []) for q in p_]
    ys = [p[1] for c in co for p in c] + [q[1] for p_ in L.get("originals", []) for q in p_]
    b = unreal.Box(unreal.Vector((min(xs) - 300) * 100, (min(ys) - 300) * 100, -500000), unreal.Vector((max(xs) + 300) * 100, (max(ys) + 300) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
    load_strip_chunks(st)
    os.environ["JINNISTAN_STREET"] = st
    importlib.reload(district_place)
    district_place.place()
    unreal.log(f"[fly-commit] placed {st}")
# hero streets already in the level: drop the floating balconies / ACs / doors of the map buildings they replaced
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
for st in os.environ.get("JINNISTAN_PROP_CLEAN", "burns_road,towers").split(","):
    if not st:
        continue
    L = json.load(open(f"{REPO}/build/hero/{st}/layout.json"))
    if not L.get("originals"):
        continue
    xs = [q[0] for p_ in L["originals"] for q in p_]; ys = [q[1] for p_ in L["originals"] for q in p_]
    b = unreal.Box(unreal.Vector((min(xs) - 60) * 100, (min(ys) - 60) * 100, -500000), unreal.Vector((max(xs) + 60) * 100, (max(ys) + 60) * 100, 500000))
    r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
    WPL.load_actors([d.get_editor_property("guid") for d in r])
    actors = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    n = district_place.clear_props(actors, [], district_place.Outlines(L["originals"]), (min(xs) - 5, min(ys) - 5, max(xs) + 5, max(ys) + 5))
    unreal.log(f"[fly-commit] {st}: removed {n} floating map props")
# map balconies / ACs / doors that hang in the air anywhere (no wall within 2 m): build/hero/floating_props.json
fp = f"{REPO}/build/hero/floating_props.json"
if os.path.exists(fp):
    pts = json.load(open(fp))
    cells = {}
    for x, y, z in pts:
        cells.setdefault((int(x // 400), int(y // 400)), []).append((x, y, z))
    killed = 0
    for (cx, cy), group in cells.items():
        b = unreal.Box(unreal.Vector((cx * 400 - 450) * 100, (cy * 400 - 450) * 100, -500000), unreal.Vector((cx * 400 + 850) * 100, (cy * 400 + 850) * 100, 500000))
        r = WPL.get_intersecting_actor_descs(b); r = r[1] if isinstance(r, tuple) else r
        WPL.load_actors([d.get_editor_property("guid") for d in r])
    for a in eas.get_all_level_actors():
        if not a.get_actor_label().startswith("Props_"):
            continue
        for comp in a.get_components_by_class(unreal.HierarchicalInstancedStaticMeshComponent):
            kill = []
            for i in range(comp.get_instance_count()):
                t = comp.get_instance_transform(i, True); t = t[1] if isinstance(t, tuple) else t
                x, y, z = t.translation.x / 100, t.translation.y / 100, t.translation.z / 100
                for px, py, pz in cells.get((int(x // 400), int(y // 400)), ()):
                    if abs(px - x) < .35 and abs(py - y) < .35 and abs(pz - z) < .6:
                        kill.append(i); break
            if kill:
                a.modify(); comp.modify(); comp.remove_instances(kill); killed += len(kill)
    unreal.log(f"[fly-commit] removed {killed} of {len(pts)} floating map props")
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_all_dirty_levels()
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
unreal.log("[fly-commit] SAVED")
