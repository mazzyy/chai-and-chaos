"""Stage 1 of the hero likeness fit (runs inside the JinnCharacter editor).

Creates /Game/Hero/MH_Hero, spawns it in a simple studio, exports the face mesh (FBX, keeps the
MetaHuman UV layout), renders orthographic front and side views once shaders settle, and runs the
MetaHuman face-contour tracker on the front render and on the reference photo.

Everything is written to OUT. Progress goes to OUT/status.json so a run can be checked from outside.
"""
import json, os, time, struct
import unreal

OUT = "/Volumes/CrucialSSD/ue_scratch/jc/out"
PHOTO = "/Volumes/CrucialSSD/ue_scratch/jc/photo_front.rgba"
PHOTO_SIZE = (887, 887)
RES = 1024
ORTHO_W = 34.0           # cm across the render: a head is ~16 cm wide, ~24 cm tall
TIMEOUT = 75 * 60        # give shader compilation up to 75 minutes
QUIT = os.environ.get("JC_NO_QUIT") is None
FROZEN = os.environ.get("JC_BUILD") == "2"      # game build: use the saved, rigged character as is
# optional: warped head (static-mesh FBX in MetaHuman UV layout) to conform to before rendering
TEMPLATE = os.environ.get("JC_TEMPLATE") or (open("/Volumes/CrucialSSD/ue_scratch/jc/template.txt").read().strip()
                                             if os.path.exists("/Volumes/CrucialSSD/ue_scratch/jc/template.txt") else "")

# optional look settings / sweeps (body constraints, skin tone, iris): see apply_body() and the look stage
LOOK_PATH = "/Volumes/CrucialSSD/ue_scratch/jc/look.json"
LOOK = json.load(open(LOOK_PATH)) if os.path.exists(LOOK_PATH) else {}

os.makedirs(OUT, exist_ok=True)
state = {"stage": "start", "t0": time.time(), "log": []}


def status(msg, **kw):
    state["log"].append(f"{time.time() - state['t0']:.0f}s {msg}")
    state.update(kw)
    unreal.log(f"[jc] {msg}")
    with open(os.path.join(OUT, "status.json"), "w") as f:
        json.dump({k: v for k, v in state.items() if k not in ("actor", "char", "caps", "rts", "sub", "world", "prev", "sky", "vaim", "vfwd", "vleft", "right")}, f, indent=1, default=str)


def v2l(v):
    return [v.x, v.y, v.z]


def track(sub, colors, w, h, name):
    r = sub.track_face_landmarks_from_image(colors, w, h)
    # Python may return (ok, curves) or just the curves map (the bool folded away)
    if isinstance(r, tuple) and len(r) == 2 and isinstance(r[0], bool):
        ok, curves = r
    else:
        ok, curves = (r is not None and len(r) > 0), r
    status(f"track {name}: return type {type(r).__name__}")
    data = {str(k): [[p.x, p.y] for p in v.tracking_points] for k, v in curves.items()} if ok else {}
    with open(os.path.join(OUT, f"track_{name}.json"), "w") as f:
        json.dump({"ok": bool(ok), "w": w, "h": h, "curves": data}, f)
    status(f"tracked {name}: ok={ok} curves={len(data)}")


def save_colors(colors, w, h, name):
    buf = bytearray(w * h * 4)
    for i, c in enumerate(colors):
        buf[i * 4:i * 4 + 4] = bytes((c.r, c.g, c.b, c.a))
    with open(os.path.join(OUT, f"{name}.rgba"), "wb") as f:
        f.write(struct.pack("<II", w, h))
        f.write(buf)


def optional(obj, name, *args):
    """Call obj.name(*args) if Python can see it; log and continue otherwise."""
    fn = getattr(obj, name, None)
    if fn is None:
        status(f"skip {name}: not exposed to Python")
        return None
    return fn(*args)


def introspect():
    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    api = {"subsystem": sorted(m for m in dir(sub) if not m.startswith("_"))}
    for cls in ("ImportFromTemplateParams", "MetaHumanCharacterFitToVerticesParams", "ConformTargetParams",
                "MetaHumanCharacterSkinSettings", "MetaHumanCharacterEyesSettings", "MetaHumanCharacterAutoRiggingRequestParams",
                "MetaHumanCharacterEditorBuildParameters", "MetaHumanCharacter", "MetaHumanCharacterBodyConstraint",
                "MetaHumanCharacterHeadModelSettings", "MetaHumanCharacterMakeupSettings"):
        c = getattr(unreal, cls, None)
        api[cls] = sorted(m for m in dir(c) if not m.startswith("_")) if c else None
    with open(os.path.join(OUT, "api.json"), "w") as f:
        json.dump(api, f, indent=1)


def dump_settings(char, sub):
    """Current look settings (skin, eyes, makeup, head model) and the body constraints, as text,
    so the next steps (skin tone, eyes, body measurements) know the exact field names and values."""
    out = {}
    for k in ("skin_settings", "eyes_settings", "makeup_settings", "head_model_settings", "preview_material_type", "fixed_body_type"):
        try:
            v = char.get_editor_property(k)
            out[k] = v.export_text() if hasattr(v, "export_text") else str(v)
        except Exception as e:
            out[k] = f"<{e}>"
    try:
        out["body_constraints"] = [c.export_text() for c in sub.get_body_constraints(char)]
    except Exception as e:
        out["body_constraints"] = f"<{e}>"
    with open(os.path.join(OUT, "settings.json"), "w") as f:
        json.dump(out, f, indent=1)


def setup():
    introspect()
    # stay in the editor's start-up world: new_level() trips a GC assert (Mass keeps the old world alive)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -25, 0))
    sun.light_component.set_intensity(6.0)
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300))
    sky.light_component.set_intensity(1.5)
    sky.light_component.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_CAPTURED_SCENE)
    atm = eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    path = "/Game/Hero/MH_Hero"
    char = unreal.EditorAssetLibrary.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else \
        tools.create_asset("MH_Hero", "/Game/Hero", unreal.MetaHumanCharacter, unreal.MetaHumanCharacterFactoryNew())
    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    try:   # realistic "Skin" preview instead of the colour-coded topology material (better for the tracker)
        char.set_editor_property("preview_material_type", unreal.MetaHumanCharacterSkinPreviewMaterial.EDITABLE)
    except Exception as e:
        status(f"preview material not set: {e}")
    if not sub.try_add_object_to_edit(char):
        raise RuntimeError("try_add_object_to_edit failed")
    optional(sub, "assemble_for_preview", char)
    unreal.EditorAssetLibrary.save_loaded_asset(char, False)
    if not FROZEN:      # a rigged character must not be edited (that would delete the rig)
        if LOOK.get("body"):
            try:
                apply_body(sub, char, LOOK["body"])
            except Exception as e:
                status(f"body constraints failed: {e!r}")
        if LOOK.get("extra"):
            try:
                apply_extra(sub, char, LOOK["extra"])
            except Exception as e:
                import traceback
                status(f"extra settings failed: {e!r}", extra_trace=traceback.format_exc())
        for slot, name in LOOK.get("grooms", {}).items():
            try:
                apply_groom(sub, char, slot, name)
            except Exception as e:
                import traceback
                status(f"groom {slot} failed: {e!r}", groom_trace=traceback.format_exc())
        if LOOK.get("groom_params") is not None:
            try:
                groom_params(sub, char, {k.lower(): v for k, v in LOOK["groom_params"].items()})
            except Exception as e:
                import traceback
                status(f"groom params failed: {e!r}", gp_trace=traceback.format_exc())
        for k in ("skin", "iris"):
            if LOOK.get(k):
                try:
                    apply_look(sub, char, k, *LOOK[k])
                except Exception as e:
                    status(f"{k} settings failed: {e!r}")
        if TEMPLATE:
            conform_to_template(sub, char, TEMPLATE)
    try:
        dump_settings(char, sub)
    except Exception as e:
        status(f"settings dump failed: {e}")
    optional(sub, "assemble_for_preview", char)
    actor = sub.spawn_meta_human_actor(char, True)
    for cmd in LOOK.get("cvars", []):
        unreal.SystemLibrary.execute_console_command(None, cmd)
        status(f"console: {cmd}")
    state.update(char=char, sub=sub, actor=actor, sun=sun, sky=sky, world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world())
    status("spawned", stage="spawned", actor_name=str(actor))
    try:
        groom_diag("spawn")
    except Exception as e:
        status(f"groom diag failed: {e!r}")


GROOM_PROPS = ("hair_component", "eyebrows_component", "beard_component", "mustache_component",
               "eyelashes_component", "peachfuzz_component")


def groom_diag(tag):
    """Log what each groom component of the spawned actor holds (asset, binding, visibility) plus hair cvars."""
    actor, out = state.get("actor"), {}
    for pn in GROOM_PROPS:
        try:
            gc = actor.get_editor_property(pn)
        except Exception as e:
            out[pn] = f"<{e}>"; continue
        if gc is None:
            out[pn] = None; continue
        ga, ba = _safe_get(gc, "groom_asset"), _safe_get(gc, "binding_asset")
        par = gc.get_attach_parent()
        out[pn] = {"groom": ga.get_name() if ga else None, "binding": ba.get_name() if ba else None,
                   "visible": gc.is_visible(),
                   "parent": par.get_name() if par else None, "loc": v2l(gc.get_world_location())}
    cv = {}
    for n in ("r.HairStrands.Strands", "r.HairStrands.Cards", "r.HairStrands.Meshes", "r.HairStrands.UseCardsInsteadOfStrands",
              "r.SkinCache.Mode", "r.SkinCache.DefaultBehavior", "r.HairStrands.Binding"):
        try:
            cv[n] = unreal.SystemLibrary.get_console_variable_int_value(n)
        except Exception as e:
            cv[n] = f"<{e}>"
    try:
        comps = [f"{c.get_name()}:{type(c).__name__}" for c in actor.get_components_by_class(unreal.ActorComponent)]
    except Exception as e:
        comps = [f"<{e}>"]
    status(f"groom diag {tag}", **{"groom_diag_" + tag: out, "hair_cvars": cv, "actor_comps": comps})


def apply_body(sub, char, targets):
    """Activate body constraints {name: target} (names as get_body_constraints reports them)."""
    cons = list(sub.get_body_constraints(char))
    names = []
    for c in cons:
        n = str(c.get_editor_property("name"))
        if n in targets:
            c.set_editor_property("is_active", True)
            c.set_editor_property("target_measurement", float(targets[n]))
            names.append(n)
    sub.set_body_constraints(char, cons)
    optional(sub, "commit_body_state", char)
    after = {str(c.get_editor_property("name")): round(c.get_editor_property("target_measurement"), 1)
             for c in sub.get_body_constraints(char) if str(c.get_editor_property("name")) in targets}
    status(f"body constraints set: {names}", body_after=after)


def apply_look(sub, char, kind, u, v):
    """kind 'skin': skin tone chart (U, V). kind 'iris': primary iris colour chart (U, V), both eyes."""
    if kind == "skin":
        ss = char.get_editor_property("skin_settings")
        sk = ss.get_editor_property("skin")
        sk.set_editor_property("u", float(u)); sk.set_editor_property("v", float(v))
        ss.set_editor_property("skin", sk)
        sub.commit_skin_settings(char, ss)
    else:
        es = char.get_editor_property("eyes_settings")
        for side in ("eye_left", "eye_right"):
            e = es.get_editor_property(side)
            ir = e.get_editor_property("iris")
            ir.set_editor_property("primary_color_u", float(u)); ir.set_editor_property("primary_color_v", float(v))
            e.set_editor_property("iris", ir); es.set_editor_property(side, e)
        sub.commit_eyes_settings(char, es)


COMMIT = {"skin_settings": "commit_skin_settings", "eyes_settings": "commit_eyes_settings",
          "head_model_settings": "commit_head_model_settings", "makeup_settings": "commit_makeup_settings"}


def apply_extra(sub, char, items):
    """items: [[dotted.path, value], ...], e.g. ["head_model_settings.eyelashes.type", "LONG_SLIGHT_CURL"].
    The first part is a MetaHumanCharacter settings struct; enum values are given by name."""
    by_root = {}
    for path, val in items:
        by_root.setdefault(path.split(".")[0], []).append((path.split(".")[1:], val))
    for root, sets in by_root.items():
        top = char.get_editor_property(root)
        for keys, val in sets:
            chain = [top]
            for k in keys[:-1]:
                chain.append(chain[-1].get_editor_property(k))
            cur = chain[-1].get_editor_property(keys[-1])
            if isinstance(cur, unreal.EnumBase) and isinstance(val, str):
                val = getattr(type(cur), val)
            elif isinstance(cur, float):
                val = float(val)
            chain[-1].set_editor_property(keys[-1], val)
            for i in range(len(chain) - 1, 0, -1):          # write the modified copies back up the chain
                chain[i - 1].set_editor_property(keys[i - 1], chain[i])
        getattr(sub, COMMIT[root])(char, top)
        status(f"extra {root}: {[('.'.join(k), v) for k, v in sets]}")


GROOM_DIR = {"hair": "Hair", "eyebrows": "Eyebrows", "mustache": "Mustaches", "beard": "Beards",
             "peachfuzz": "Peachfuzz", "eyelashes": "Eyelashes"}


def apply_groom(sub, char, slot, name):
    """Put the engine's groom wardrobe item WI_<name> into the character's <slot> (Hair, Eyebrows,
    Mustache, Beard, Peachfuzz). name None/"" clears the slot."""
    coll = sub.get_preview_collection(char)
    slots = [str(x) for x in coll.get_slot_names()]
    real = next((x for x in slots if x.lower() == slot.lower()), None) or \
        next((x for x in slots if slot.lower() in x.lower()), None)
    if real is None:
        raise RuntimeError(f"no slot like {slot} in {slots}")
    inst = coll.get_editor_property("default_instance")
    if not name:
        inst.set_single_slot_selection(real, unreal.MetaHumanPaletteItemKey())
    else:
        path = f"/MetaHumanCharacter/Optional/Grooms/Bindings/{GROOM_DIR[slot.lower()]}/WI_{name}"
        wi = unreal.load_asset(path)
        if wi is None:
            raise RuntimeError(f"missing wardrobe item {path}")
        keys = list(coll.get_item_keys_for_wardrobe_item(wi))
        key = keys[0] if keys else coll.try_add_item_from_wardrobe_item(real, wi)
        if key is None:
            raise RuntimeError(f"could not add {name} to {real}")
        inst.set_single_slot_selection(real, key)
    sub.on_edit_preview_collection(char)
    optional(sub, "assemble_for_preview", char)     # the spawned actor only shows what the last assembly produced
    if "slots_logged" not in state:
        state["slots_logged"] = True
        status(f"collection slots: {slots}")
    status(f"groom {real} <- {name}")


def groom_params(sub, char, values):
    """Log every groom instance parameter (name, type, value) and set floats whose name matches a key of
    values (case-insensitive), e.g. {"melanin": 1.0, "redness": 0.1}: the hair/brow/moustache colour."""
    lib = unreal.MetaHumanCharacterInstanceParameterBlueprintLibrary
    inst = sub.get_preview_collection(char).get_editor_property("default_instance")
    dump, changed = {}, []
    for ip in inst.get_instance_parameter_item_paths():
        try:
            key = ip.get_editor_property("item").export_text()
        except Exception:
            key = str(ip)
        for prm in inst.get_instance_parameters(ip):
            n, t = str(prm.name), prm.type
            try:
                val = lib.get_float(prm) if t == unreal.MetaHumanCharacterInstanceParameterType.FLOAT else \
                    lib.get_color(prm) if t == unreal.MetaHumanCharacterInstanceParameterType.COLOR else \
                    lib.get_bool(prm) if t == unreal.MetaHumanCharacterInstanceParameterType.BOOL else None
            except Exception as e:
                val = f"<{e}>"
            dump.setdefault(key[-120:], []).append(f"{n}:{t.name if hasattr(t, 'name') else t}={val}")
            want = values.get(n.lower())
            if want is not None and t == unreal.MetaHumanCharacterInstanceParameterType.FLOAT:
                ok = lib.set_float(prm, float(want))
                changed.append((key[-60:], n, ok, lib.get_float(prm)))
    sub.on_edit_preview_collection(char)
    status(f"groom params set: {changed}", groom_params=dump)


def conform_to_template(sub, char, fbx):
    task = unreal.AssetImportTask()
    task.filename = fbx
    task.destination_path = "/Game/Hero/Fit"
    task.destination_name = os.path.splitext(os.path.basename(fbx))[0]
    task.automated = True
    task.replace_existing = True
    task.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    paths = list(task.imported_object_paths)
    meshes = [unreal.load_asset(p) for p in paths]
    mesh = next((m for m in meshes if isinstance(m, (unreal.StaticMesh, unreal.SkeletalMesh))), None)
    if mesh is None:
        raise RuntimeError(f"template import gave {paths}")
    params = unreal.ImportFromTemplateParams()
    wanted = {"use_eye_meshes": False, "use_teeth_mesh": False, "match_vertices_by_u_vs": True, "isolate_head_from_body": False}
    for k, v in wanted.items():
        try:
            params.set_editor_property(k, v)
        except Exception as e:
            status(f"template param {k} not set: {e}")
    status("template params: " + ", ".join(f"{k}={_safe_get(params, k)}" for k in list(wanted) + ["alignment_options"]))
    res = sub.import_from_template(char, mesh, None, None, None, params)
    status(f"import_from_template -> {res}", template=fbx)
    optional(sub, "commit_face_state", char)
    optional(sub, "assemble_for_preview", char)
    unreal.EditorAssetLibrary.save_loaded_asset(char, False)


def _safe_get(obj, k):
    try:
        return obj.get_editor_property(k)
    except Exception:
        return None


def _import_texture(png, dest, name):
    t = unreal.AssetImportTask()
    t.filename = png; t.destination_path = dest; t.destination_name = name
    t.automated = True; t.replace_existing = True; t.save = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return unreal.load_asset(f"{dest}/{name}")


def _make_material(dest, name, tex=None, tiling=7.0, color=(0.85, 0.82, 0.74), rough=0.85):
    mel = unreal.MaterialEditingLibrary
    path = f"{dest}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, dest, unreal.Material, unreal.MaterialFactoryNew())
    if tex:
        tc = mel.create_material_expression(m, unreal.MaterialExpressionTextureCoordinate, -700, 0)
        tc.set_editor_property("u_tiling", tiling); tc.set_editor_property("v_tiling", tiling)
        ts = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, 0)
        ts.set_editor_property("texture", tex)
        mel.connect_material_expressions(tc, "", ts, "UVs")
        mel.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -400, 0)
        c.set_editor_property("constant", unreal.LinearColor(*color, 1.0))
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -400, 250)
    r.set_editor_property("r", rough)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m)
    return m


def attach_outfit(body):
    """Import the draped outfit FBX onto the body's skeleton, give it the cotton material and attach it
    to the body with leader pose. LOOK["outfit"] = {"fbx": ..., "fabric": png, "tiling": 7}."""
    cfg = LOOK["outfit"]
    dest = "/Game/Hero/Outfit"
    name = os.path.splitext(os.path.basename(cfg["fbx"]))[0]
    body_mesh = body.get_skinned_asset()
    skel = body_mesh.get_editor_property("skeleton")
    t = unreal.AssetImportTask()
    t.filename = cfg["fbx"]; t.destination_path = dest; t.destination_name = name
    t.automated = True; t.replace_existing = True; t.save = False
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("skeleton", skel)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    t.options = ui
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    paths = list(t.imported_object_paths)
    mesh = next((m for m in (unreal.load_asset(p) for p in paths) if isinstance(m, unreal.SkeletalMesh)), None)
    if mesh is None:
        raise RuntimeError(f"outfit import gave {paths}")
    tex = _import_texture(cfg["fabric"], dest, "T_Hero_Cotton") if cfg.get("fabric") else None
    cotton = _make_material(dest, "M_Hero_Cotton", tex, cfg.get("tiling", 7.0))
    button = _make_material(dest, "M_Hero_Button", None, color=(0.80, 0.77, 0.70), rough=0.35)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    act = eas.spawn_actor_from_class(unreal.SkeletalMeshActor, body.get_world_location(), body.get_world_rotation())
    comp = act.skeletal_mesh_component
    comp.set_skinned_asset_and_update(mesh)
    n_mat = len(mesh.materials)
    comp.set_material(0, cotton)
    if n_mat > 1:
        comp.set_material(1, button)
    act.attach_to_component(body, "", unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET,
                            unreal.AttachmentRule.KEEP_WORLD, False)
    comp.set_leader_pose_component(body, True)
    msk = mesh.get_editor_property("skeleton")
    status("outfit attached", outfit=mesh.get_path_name(), skeleton=msk.get_path_name() if msk else None,
           body_skeleton=skel.get_path_name() if skel else None, materials=n_mat, paths=paths,
           bounds=str(comp.get_editor_property("bounds_scale")))
    state["outfit"] = act


def inspect_and_export():
    actor, sub, char = state["actor"], state["sub"], state["char"]
    comps = actor.get_components_by_class(unreal.SkeletalMeshComponent)
    info = []
    face = body = None
    for c in comps:
        m = c.get_skinned_asset()
        name = c.get_name()
        info.append({"comp": name, "mesh": m.get_path_name() if m else None,
                     "loc": v2l(c.get_world_location()), "rot": [c.get_world_rotation().roll, c.get_world_rotation().pitch, c.get_world_rotation().yaw]})
        if m and "face" in name.lower(): face = c
        if m and "body" in name.lower(): body = c
    # the conform template (a static mesh) can end up drawn on top of the face, which z-fights into
    # horizontal bands in the renders: list every primitive in the world and hide template meshes
    scene, hidden = [], []
    eas0 = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for act in eas0.get_all_level_actors():
        for pc in act.get_components_by_class(unreal.PrimitiveComponent):
            m = None
            if isinstance(pc, unreal.StaticMeshComponent):
                m = pc.static_mesh
            elif isinstance(pc, unreal.SkinnedMeshComponent):
                m = pc.get_skinned_asset()
            mname = m.get_name() if m else ""
            scene.append(f"{act.get_name()}.{pc.get_name()}:{type(pc).__name__}:{mname}:vis={pc.is_visible()}")
            if mname.startswith("HeroTemplate"):
                pc.set_visibility(False, True)
                pc.set_hidden_in_game(True)
                hidden.append(f"{act.get_name()}.{pc.get_name()}")
    status(f"scene primitives: {len(scene)}, hid templates: {hidden}", scene=scene)
    lm = sub.get_face_landmarks(char)
    head = body.get_socket_location("head") if body else unreal.Vector(0, 0, 160)
    status("components", components=info, head=v2l(head), n_landmarks=len(lm))
    with open(os.path.join(OUT, "landmarks_initial.json"), "w") as f:
        json.dump([v2l(p) for p in lm], f)

    # face mesh export (FBX keeps UVs, which ImportFromTemplate matches by)
    if face:
        t = unreal.AssetExportTask()
        t.object = face.get_skinned_asset()
        t.filename = os.path.join(OUT, "face_default.fbx")
        t.automated = True
        t.prompt = False
        t.replace_identical = True
        ok = unreal.Exporter.run_asset_export_task(t)
        status(f"face export ok={ok}", face_comp=face.get_name(), face_xform=[v2l(face.get_world_location()),
               [face.get_world_rotation().roll, face.get_world_rotation().pitch, face.get_world_rotation().yaw],
               v2l(face.get_world_scale())])

    # body mesh + skeleton + skin weights: the base the outfits are draped on and skinned from
    if body:
        t = unreal.AssetExportTask()
        t.object = body.get_skinned_asset()
        t.filename = os.path.join(OUT, "body_default.fbx")
        t.automated = True
        t.prompt = False
        t.replace_identical = True
        ok = unreal.Exporter.run_asset_export_task(t)
        status(f"body export ok={ok}", body_comp=body.get_name(), body_mesh=t.object.get_path_name(),
               body_xform=[v2l(body.get_world_location()),
                           [body.get_world_rotation().roll, body.get_world_rotation().pitch, body.get_world_rotation().yaw],
                           v2l(body.get_world_scale())])

    if LOOK.get("outfit") and body:
        try:
            attach_outfit(body)
        except Exception as e:
            import traceback
            status(f"outfit failed: {e!r}", outfit_trace=traceback.format_exc())

    # cameras: forward = from head bone toward landmark centroid (horizontal)
    cx = sum(p.x for p in lm) / len(lm); cy = sum(p.y for p in lm) / len(lm); cz = sum(p.z for p in lm) / len(lm)
    centre = unreal.Vector(cx, cy, cz) if lm else head
    fwd = unreal.Vector(centre.x - head.x, centre.y - head.y, 0.0)
    if fwd.length() < 1e-3:
        fwd = unreal.Vector(0, 1, 0)
    fwd = fwd.normal()
    left = unreal.Vector(-fwd.y, fwd.x, 0.0)
    aim = unreal.Vector(head.x, head.y, (head.z + cz) / 2 if lm else head.z)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    caps, rts = {}, {}
    views = {"front": fwd, "side": left}
    for name, d in views.items():
        loc = aim + d * 300.0
        rot = unreal.MathLibrary.find_look_at_rotation(loc, aim)
        cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, loc, rot)
        cc = cap.capture_component2d
        cc.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
        cc.ortho_width = ORTHO_W
        cc.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        cc.capture_every_frame = False
        cc.capture_on_movement = False
        rt = unreal.RenderingLibrary.create_render_target2d(state["world"], RES, RES, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        cc.texture_target = rt
        caps[name], rts[name] = cc, rt
    # light from camera side, a little above
    state["sun"].set_actor_rotation(unreal.MathLibrary.find_look_at_rotation(aim + fwd * 300 + unreal.Vector(0, 0, 80), aim), False)
    state["sky"].light_component.set_intensity(3.0)   # soft fill so deep-set eyes are not in black shadow
    state.update(caps=caps, rts=rts, vaim=aim, vfwd=fwd, vleft=left)
    status("cameras", stage="capturing", aim=v2l(aim), fwd=v2l(fwd), left=v2l(left), ortho_w=ORTHO_W, res=RES)


def capture_all(tag):
    out = {}
    for name, cc in state["caps"].items():
        cc.capture_scene()
        cols = unreal.RenderingLibrary.read_render_target(state["world"], state["rts"][name])
        out[name] = cols
    return out


def mean_diff(a, b):
    n = min(len(a), len(b))
    step = 97
    s = 0
    for i in range(0, n, step):
        s += abs(a[i].r - b[i].r) + abs(a[i].g - b[i].g) + abs(a[i].b - b[i].b)
    return s / (3 * (n // step + 1))


def finish(cols):
    for name, c in cols.items():
        save_colors(c, RES, RES, f"render_{name}")
    raw = open(PHOTO, "rb").read()
    w, h = PHOTO_SIZE
    photo = [unreal.Color(r=raw[i], g=raw[i + 1], b=raw[i + 2], a=255) for i in range(0, len(raw), 4)]
    track(state["sub"], photo, w, h, "photo_front")
    track(state["sub"], cols["front"], RES, RES, "render_front")
    if LOOK.get("sweep") or LOOK.get("body_shot"):
        look_setup()
        status("look setup", stage="look")
    else:
        status("done", stage="done")



# ---------------- look stage: calibrated skin / iris sweeps and a full-body shot ----------------
CARD_ALBEDO = 0.75     # the hero's white cotton kameez, the photo's white reference
look = {"queue": [], "res": {}, "bias": 0.0, "cal": 0, "wait": 0}


def _patch_mean(cols, x, y, r):
    acc, n = [0, 0, 0], 0
    for yy in range(int(y - r), int(y + r)):
        for xx in range(int(x - r), int(x + r)):
            c = cols[yy * RES + xx]; acc[0] += c.r; acc[1] += c.g; acc[2] += c.b; n += 1
    return [a / max(n, 1) for a in acc]


def _ring_median(cols, x, y, r):
    """Iris colour: median of a ring around the pupil (r is the iris-centre patch radius, ~0.035 eye spacings)."""
    px = []
    for yy in range(int(y - 2.3 * r), int(y + 2.3 * r) + 1):
        for xx in range(int(x - 2.3 * r), int(x + 2.3 * r) + 1):
            d2 = (xx - x) ** 2 + (yy - y) ** 2
            if (1.4 * r) ** 2 <= d2 <= (2.2 * r) ** 2:      # iris ~2.5 r, pupil ~1.1 r
                c = cols[yy * RES + xx]; px.append((c.r + c.g + c.b, c.r, c.g, c.b))
    px.sort()
    m = px[len(px) // 2] if px else (0, 0, 0, 0)
    return [m[1], m[2], m[3]]


def _project(p):
    q = p - state["vaim"]
    return RES / 2 + q.dot(state["right"]) / (ORTHO_W / RES), RES / 2 - q.z / (ORTHO_W / RES)


def respawn_actor():
    sub, char = state["sub"], state["char"]
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    old = state.get("actor")
    if old is not None:
        eas.destroy_actor(old)
    state["actor"] = sub.spawn_meta_human_actor(char, True)


def look_setup():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    aim, fwd, left = state["vaim"], state["vfwd"], state["vleft"]
    right = left * -1.0
    state.update(right=right)
    # white card: 7 cm plane facing the camera, beside the cheek
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    mp = "/Game/Hero/Calib/M_Card75"
    if unreal.EditorAssetLibrary.does_asset_exist(mp):
        mat = unreal.load_asset(mp)
    else:
        mat = tools.create_asset("M_Card75", "/Game/Hero/Calib", unreal.Material, unreal.MaterialFactoryNew())
        mel = unreal.MaterialEditingLibrary
        bc = mel.create_material_expression(mat, unreal.MaterialExpressionConstant3Vector, -300, 0)
        bc.set_editor_property("constant", unreal.LinearColor(CARD_ALBEDO, CARD_ALBEDO, CARD_ALBEDO, 1))
        mel.connect_material_property(bc, "", unreal.MaterialProperty.MP_BASE_COLOR)
        ro = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 200)
        ro.set_editor_property("r", 0.9)
        mel.connect_material_property(ro, "", unreal.MaterialProperty.MP_ROUGHNESS)
        mel.recompile_material(mat)
    card_pos = aim + right * 12.5 + fwd * 5.0 + unreal.Vector(0, 0, -5.0)
    card = eas.spawn_actor_from_class(unreal.StaticMeshActor, card_pos, unreal.MathLibrary.make_rot_from_z(fwd))
    smc = card.static_mesh_component
    smc.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Plane.Plane"))
    smc.set_material(0, mat)
    card.set_actor_scale3d(unreal.Vector(0.07, 0.07, 0.07))
    cu, cv = _project(card_pos)
    state.update(card_px=[cu, cv], card=card)
    # manual exposure on the front capture (bias calibrated so the card shows like the photo's kameez)
    cc = state["caps"]["front"]
    pps = cc.get_editor_property("post_process_settings")
    for k, v in (("override_auto_exposure_method", True), ("auto_exposure_method", unreal.AutoExposureMethod.AEM_MANUAL),
                 ("override_auto_exposure_apply_physical_camera_exposure", True), ("auto_exposure_apply_physical_camera_exposure", False),
                 ("override_auto_exposure_bias", True), ("auto_exposure_bias", 0.0)):
        try:
            pps.set_editor_property(k, v)
        except Exception as e:
            status(f"pps {k}: {e}")
    cc.set_editor_property("post_process_settings", pps)
    cc.set_editor_property("post_process_blend_weight", 1.0)
    # queue: exposure calibration first, then the sweeps, then the body shot
    q = [("cal", None)] * 4
    for kind in ("skin", "iris", "groom"):
        for uv in LOOK.get("sweep", {}).get(kind, []):
            q.append((kind, uv))
    if LOOK.get("skin"): q.append(("skin", LOOK["skin"]))       # leave the chosen values applied
    if LOOK.get("iris"): q.append(("iris", LOOK["iris"]))
    if LOOK.get("body_shot"): q.append(("body", None))
    look["queue"] = q
    look["wait"] = time.time()


def _regions_from_track(curves):
    import math
    eL, eR = curves.get("crv_eyelid_lower_l"), curves.get("crv_eyelid_lower_r")
    uL, uR = curves.get("crv_eyelid_upper_l"), curves.get("crv_eyelid_upper_r")
    mx = lambda c: sum(p[0] for p in c) / len(c)
    my = lambda c: sum(p[1] for p in c) / len(c)
    d = abs(mx(eL) - mx(eR)); ex = (mx(eL) + mx(eR)) / 2; ey = (my(eL) + my(eR)) / 2
    sg = 1 if mx(eL) > ex else -1
    return {"forehead": (ex, ey - 0.55 * d, 0.16 * d),
            "cheek_l": (mx(eL) + sg * 0.12 * d, ey + 0.62 * d, 0.11 * d),
            "cheek_r": (mx(eR) - sg * 0.12 * d, ey + 0.62 * d, 0.11 * d),
            "iris_l": ((mx(eL) + mx(uL)) / 2, (my(eL) + my(uL)) / 2, 0.035 * d),
            "iris_r": ((mx(eR) + mx(uR)) / 2, (my(eR) + my(uR)) / 2, 0.035 * d)}


def look_step():
    """One queued look item per call, each after the material/texture update has had time to land."""
    if time.time() - look["wait"] < 12:
        return
    if not look["queue"]:
        with open(os.path.join(OUT, "look_sweep.json"), "w") as f:
            json.dump(look["res"], f, indent=1)
        status("look done", stage="done")
        return
    kind, uv = look["queue"][0]
    sub, char, cc = state["sub"], state["char"], state["caps"]["front"]
    if kind in ("skin", "iris", "groom") and look.get("applied") != (kind, uv):
        try:
            if kind == "groom":
                apply_groom(sub, char, *uv)
                if LOOK.get("groom_params"):
                    try:
                        groom_params(sub, char, {k.lower(): v for k, v in LOOK["groom_params"].items()})
                    except Exception as e:
                        status(f"groom params failed: {e!r}")
                optional(sub, "assemble_for_preview", char)
                respawn_actor()     # a swapped groom only gets bound to the face on a freshly spawned actor
            else:
                apply_look(sub, char, kind, *uv)
        except Exception as e:
            status(f"look {kind} {uv} failed: {e!r}")
            look["queue"].pop(0)
            return
        look["applied"] = (kind, uv)
        # bindings are built asynchronously: head hair (many strands) needs minutes, brows/moustache seconds
        look["wait"] = time.time() + ((LOOK.get("hair_wait", 150) if uv[0] == "Hair" else LOOK.get("groom_wait", 60)) if kind == "groom" else 0)
        return
    look["queue"].pop(0)
    if kind == "body":
        body_shot()
        look["wait"] = time.time()
        return
    cc.capture_scene()
    cols = unreal.RenderingLibrary.read_render_target(state["world"], state["rts"]["front"])
    if kind == "groom":
        tag = f"groom_{uv[0]}_{uv[1]}"
        try:
            groom_diag(tag)
        except Exception as e:
            status(f"groom diag failed: {e!r}")
        save_colors(cols, RES, RES, tag)
        sc = state["caps"]["side"]
        sc.set_editor_property("post_process_settings", cc.get_editor_property("post_process_settings"))
        sc.capture_scene()
        save_colors(unreal.RenderingLibrary.read_render_target(state["world"], state["rts"]["side"]), RES, RES, tag + "_side")
        look["res"].setdefault("groom", []).append({"uv": uv, "file": tag})
        status(f"look groom {uv} saved")
        if not look["queue"] or look["queue"][0][0] == "body":
            save_colors(cols, RES, RES, "look_final")
            save_colors(unreal.RenderingLibrary.read_render_target(state["world"], state["rts"]["side"]), RES, RES, "look_final_side")
        return
    cu, cv = state["card_px"]
    card = _patch_mean(cols, cu, cv, 25)
    if kind == "cal":
        # bring the card to the photo kameez's display level (mean 226 of 255), in stops, via linearised sRGB
        lin = lambda x: (x / 255 / 12.92) if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4
        import math
        m = sum(card) / 3
        step = math.log2(lin(226.0) / max(lin(m), 1e-4))
        # capture exposure overrides are ignored here, so scale the lights instead (same effect on the image)
        look["bias"] += max(-3.0, min(3.0, step))
        f = 2.0 ** max(-3.0, min(3.0, step))
        for L in (state["sun"], state["sky"]):
            lc = L.light_component
            lc.set_intensity(lc.get_editor_property("intensity") * f)
        look["res"].setdefault("calibration", []).append({"card": card, "bias_next": look["bias"]})
        status(f"exposure cal: card {[round(c) for c in card]} -> bias {look['bias']:.2f}")
        if len(look["res"]["calibration"]) == 1:
            save_colors(cols, RES, RES, "look_first")
        look["wait"] = time.time() - 8
        return
    if "regions" not in look:
        r = sub.track_face_landmarks_from_image(cols, RES, RES)
        curves = r[1] if isinstance(r, tuple) else r
        look["regions"] = _regions_from_track({str(k): [[p.x, p.y] for p in v.tracking_points] for k, v in curves.items()})
        look["res"]["regions"] = look["regions"]
    vals = {k: (_ring_median(cols, *reg) if k.startswith("iris") else _patch_mean(cols, *reg)) for k, reg in look["regions"].items()}
    vals["card"] = card
    look["res"].setdefault(kind, []).append({"uv": uv, "vals": vals})
    status(f"look {kind} {uv}: forehead {[round(c) for c in vals['forehead']]} card {[round(c) for c in card]}")
    if look["queue"] and look["queue"][0][0] == "body" or not look["queue"]:
        save_colors(cols, RES, RES, "look_final")
        sc = state["caps"]["side"]
        sc.set_editor_property("post_process_settings", cc.get_editor_property("post_process_settings"))
        sc.capture_scene()
        save_colors(unreal.RenderingLibrary.read_render_target(state["world"], state["rts"]["side"]), RES, RES, "look_final_side")


def body_shot():
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if state.get("card"):                              # the exposure card floats by the head: not in body shots
        state["card"].set_actor_hidden_in_game(True)
        state["card"].static_mesh_component.set_visibility(False, True)
    fwd = state["vfwd"]
    centre = unreal.Vector(state["vaim"].x, state["vaim"].y, 92.0)
    loc = centre + fwd * 600.0
    cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, loc, unreal.MathLibrary.find_look_at_rotation(loc, centre))
    c = cap.capture_component2d
    c.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
    c.ortho_width = 200.0
    c.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    c.capture_every_frame = False
    rt = unreal.RenderingLibrary.create_render_target2d(state["world"], RES, RES, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    c.texture_target = rt
    c.capture_scene()
    save_colors(unreal.RenderingLibrary.read_render_target(state["world"], rt), RES, RES, "render_body")
    side = eas.spawn_actor_from_class(unreal.SceneCapture2D, centre + state["vleft"] * 600.0,
                                      unreal.MathLibrary.find_look_at_rotation(centre + state["vleft"] * 600.0, centre))
    c2 = side.capture_component2d
    c2.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
    c2.ortho_width = 200.0
    c2.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    c2.capture_every_frame = False
    rt2 = unreal.RenderingLibrary.create_render_target2d(state["world"], RES, RES, unreal.TextureRenderTargetFormat.RTF_RGBA8)
    c2.texture_target = rt2
    c2.capture_scene()
    save_colors(unreal.RenderingLibrary.read_render_target(state["world"], rt2), RES, RES, "render_body_side")
    for nm, d in (("render_body_back", fwd * -1.0), ("render_body_3q", (fwd + state["vleft"]).normal())):
        loc3 = centre + d * 600.0
        cap3 = eas.spawn_actor_from_class(unreal.SceneCapture2D, loc3, unreal.MathLibrary.find_look_at_rotation(loc3, centre))
        c3 = cap3.capture_component2d
        c3.projection_type = unreal.CameraProjectionMode.ORTHOGRAPHIC
        c3.ortho_width = 200.0
        c3.capture_source = unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        c3.capture_every_frame = False
        rt3 = unreal.RenderingLibrary.create_render_target2d(state["world"], RES, RES, unreal.TextureRenderTargetFormat.RTF_RGBA8)
        c3.texture_target = rt3
        c3.capture_scene()
        save_colors(unreal.RenderingLibrary.read_render_target(state["world"], rt3), RES, RES, nm)
    status("body shots saved")

# game build mode (env JC_BUILD=1): after the usual setup (body, skin, grooms, face template, all from
# look.json) skip the renders and assemble the character for the game. JC_AUTORIG=1 first asks Epic's
# cloud auto-rigging service for a face rig with blend shapes (the user must be signed in to Epic).
BUILD = bool(os.environ.get("JC_BUILD"))


def list_assets(path):
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    return sorted(f"{a.asset_class_path.asset_name} {a.package_name}" for a in ar.get_assets_by_path(path, recursive=True))


def build_for_game():
    char, sub = state["char"], state["sub"]
    unreal.EditorAssetLibrary.save_loaded_asset(char, False)
    for p in ("has_face_dna_blendshapes", "has_high_resolution_textures", "fixed_body_type", "template_type"):
        try:
            status(f"{p} = {char.get_editor_property(p)}")
        except Exception as e:
            status(f"{p}: {e}")
    if os.environ.get("JC_AUTORIG"):
        prm = unreal.MetaHumanCharacterAutoRiggingRequestParams()
        prm.set_editor_property("rig_type", unreal.MetaHumanRigType.JOINTS_AND_BLEND_SHAPES)
        prm.set_editor_property("blocking", True)
        prm.set_editor_property("report_progress", True)
        status("requesting auto-rig (blocking)")
        sub.request_auto_rigging(char, prm)
        status(f"auto-rig returned; blendshapes={char.get_editor_property('has_face_dna_blendshapes')}")
        unreal.EditorAssetLibrary.save_loaded_asset(char, False)
    ok = sub.can_build_meta_human(char, True)
    status(f"can_build = {ok}", can_build=ok)
    if ok and os.environ.get("JC_BUILD") == "2":
        bp = unreal.MetaHumanCharacterEditorBuildParameters()
        bp.set_editor_property("pipeline_type", unreal.MetaHumanDefaultPipelineType.OPTIMIZED)
        bp.set_editor_property("pipeline_quality", unreal.MetaHumanQualityLevel.HIGH)
        bp.set_editor_property("name_override", "MH_Hero")
        status("building (Optimized, High)")
        sub.build_meta_human(char, bp)
        # the build unpacks wherever the palette says (here /Game/Hero/Unpacked/<name>): save every dirty package
        ok_save = unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
        status(f"built; saved dirty packages: {ok_save}",
               built_assets=(list_assets("/Game/Hero/Unpacked") + list_assets("/Game/MetaHumans"))[:800])
    if not QUIT:
        # hand over to the user: open the character in the MetaHuman Creator so they can sign in to Epic
        # and press Auto-Rig / request the high-res textures themselves
        unreal.EditorAssetLibrary.save_loaded_asset(char, False)
        try:
            state["actor"].destroy_actor()
        except Exception:
            pass
        sub.remove_object_to_edit(char)          # the Creator refuses to open a character we still hold
        unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([char])
        status("opened MH_Hero in the MetaHuman Creator for the user")
    state["stage"] = "done"


tick = {"n": 0, "last": 0.0, "stable": 0, "h": None, "busy": False}


def on_tick(dt):
    # MetaHuman calls load packages and show progress bars, which tick Slate again from inside our
    # own callback; without this guard the same step re-enters itself and the editor crashes.
    if tick["busy"]:
        return
    tick["busy"] = True
    try:
        _on_tick(dt)
    finally:
        tick["busy"] = False


def _on_tick(dt):
    tick["n"] += 1
    try:
        st = state["stage"]
        if st == "start" and FROZEN and tick["n"] > 30:
            # game build only: no studio, no spawned preview actor (re-registering its components during
            # the build crashed the editor). Load the saved, rigged character and build it.
            char = unreal.load_asset("/Game/Hero/MH_Hero")
            sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
            if not sub.try_add_object_to_edit(char):
                raise RuntimeError("try_add_object_to_edit failed")
            state.update(char=char, sub=sub)
            status("loaded for build (no scene)")
            build_for_game()
        elif st == "start" and FROZEN:
            pass
        elif st == "start":
            setup()
        elif st == "spawned" and tick["n"] > 30 and BUILD:
            build_for_game()
        elif st == "spawned" and tick["n"] > 30:
            inspect_and_export()
            tick["last"] = time.time()
        elif st == "capturing" and time.time() - tick["last"] > 45:
            tick["last"] = time.time()
            cols = capture_all("probe")
            prev = state.get("prev")
            d = mean_diff(prev["front"], cols["front"]) if prev else 999
            state["prev"] = cols
            tick["stable"] = tick["stable"] + 1 if d < 0.4 else 0
            status(f"capture diff={d:.2f} stable={tick['stable']}")
            if tick["stable"] >= 3 or time.time() - state["t0"] > TIMEOUT:
                finish(cols)
        elif st == "look":
            look_step()
        elif st == "done":
            unreal.unregister_slate_post_tick_callback(tick["h"])
            if QUIT:
                unreal.SystemLibrary.quit_editor()
    except Exception as e:
        import traceback
        status("ERROR " + repr(e), stage="error", trace=traceback.format_exc())
        unreal.unregister_slate_post_tick_callback(tick["h"])
        if QUIT:
            unreal.SystemLibrary.quit_editor()


tick["h"] = unreal.register_slate_post_tick_callback(on_tick)
