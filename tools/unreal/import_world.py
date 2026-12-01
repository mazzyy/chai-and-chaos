"""Build the Jinnistan world inside Unreal Engine 5 from build/unreal (made by export_for_unreal.py).

Run INSIDE the Unreal Editor (Python Editor Script Plugin enabled):
  Tools > Execute Python Script...  ->  pick this file
or in the Output Log (Cmd mode "Python"):
  exec(open("/path/to/GTA Pakistan/tools/unreal/import_world.py").read())

What it does
  1. imports textures, prop meshes and a calibration triangle; measures how the glTF importer maps
     axes/units so placement never depends on assumptions about Unreal's conversion
  2. creates master materials (facade atlas shader, textured surfaces, paint, water, surf, ground)
     and one material instance per surface type
  3. imports every chunk / tile GLB, swaps their materials, enables complex collision
  4. creates level /Game/Jinnistan/Maps/L_Karachi with the chunks placed on the national grid,
     trees / palms / street lights / roof tanks as hierarchical instanced meshes, a ground plane,
     sun + sky atmosphere + sky light + height fog + clouds, and a PlayerStart in Saddar

Re-running skips assets that already exist (set FORCE_REIMPORT to redo them).
Data © OpenStreetMap contributors (ODbL).
"""
import json
import math
import os
from pathlib import Path

import unreal

# ------------------------------------------------------------------ settings
ONLY_REGIONS = None          # e.g. ["karachi-saddar"] for a quick first test; None = everything
MAX_CHUNKS = None            # e.g. 40 to try the pipeline fast
# the same switches from the environment (for command-line runs): JINNISTAN_REGIONS=a,b  JINNISTAN_MAX_CHUNKS=20
if os.environ.get("JINNISTAN_REGIONS"):
    ONLY_REGIONS = os.environ["JINNISTAN_REGIONS"].split(",")
if os.environ.get("JINNISTAN_MAX_CHUNKS"):
    MAX_CHUNKS = int(os.environ["JINNISTAN_MAX_CHUNKS"])
if os.environ.get("JINNISTAN_FORCE"):
    FORCE_REIMPORT = True
IMPORT_TILES = True          # sea, surf, main roads between districts
FORCE_REIMPORT = False
NANITE = True                # Nanite on city chunks and set pieces (huge draw-call / LOD win on Apple silicon)
SPAWN_CARS = True            # template Sports + Offroad cars next to the player start (E = get in / out)
GAME_ROOT = "/Game/Jinnistan"
LEVEL_PATH = f"{GAME_ROOT}/Maps/L_KarachiCity"   # World Partition: streams cells around the player
CELL_M = 800               # instances (trees, props, details) are grouped per 800 m cell so they stream too
# draw distances (metres) per instance group: small things stop drawing early (big frame-time win)
CULL_M = {"Trees": 1200, "Palms": 1200, "StreetLights": 600, "PmtTransformer": 600, "Balcony": 400, "Gate": 300,
          "Ac": 250, "Door": 250, "DoorWood": 250, "DoorCarved": 250, "DoorSteel": 250, "ChaiStall": 250,
          "Charpai": 200, "PlasticTable": 200, "FoodCart": 250, "DishAntenna": 300, "TombPanel": 300,
          "Tanks0": 400, "Tanks1": 400, "Tanks2": 400, "Bushes": 170, "Grass": 80}
NO_SHADOW = {"Ac", "Door", "DoorWood", "DoorCarved", "DoorSteel", "Charpai", "PlasticTable", "DishAntenna", "Grass"}
SIGN_DRAW_M = 350


def _export_dir():
    env = os.environ.get("JINNISTAN_UNREAL_EXPORT")
    if env:
        return Path(env)
    try:
        return Path(__file__).resolve().parents[2] / "build" / "unreal"
    except NameError:  # exec() from the Output Log has no __file__
        raise RuntimeError("Set JINNISTAN_UNREAL_EXPORT to the build/unreal folder, or run via Execute Python Script")


EXPORT = _export_dir()
ASSET_TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log(f"[jinnistan] {msg}")


# ------------------------------------------------------------------- import
def import_file(path, dest, name=None):
    """Import one file; returns the list of imported asset objects."""
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(path))
    task.set_editor_property("destination_path", dest)
    if name:
        task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    ASSET_TOOLS.import_asset_tasks([task])
    out = []
    for p in task.get_editor_property("imported_object_paths"):
        a = EAL.load_asset(str(p).split(".")[0]) if "." in str(p) else EAL.load_asset(str(p))
        if a:
            out.append(a)
    return out


def import_mesh(path, dest, name):
    existing = f"{dest}/{name}"
    if not FORCE_REIMPORT and EAL.does_asset_exist(existing):
        a = EAL.load_asset(existing)
        if isinstance(a, unreal.StaticMesh):
            return a
    for a in import_file(path, dest):
        if isinstance(a, unreal.StaticMesh):
            return a
    # some importer versions prefix names; look the mesh up in the folder
    for p in EAL.list_assets(dest, recursive=False):
        if name.lower() in p.lower():
            a = EAL.load_asset(p)
            if isinstance(a, unreal.StaticMesh):
                return a
    unreal.log_warning(f"[jinnistan] no static mesh imported from {path}")
    return None


def import_texture(fname, srgb=True, normal=False):
    dest = f"{GAME_ROOT}/Textures"
    name = "T_" + Path(fname).stem
    path = f"{dest}/{name}"
    if not FORCE_REIMPORT and EAL.does_asset_exist(path):
        return EAL.load_asset(path)
    objs = import_file(EXPORT / "textures" / fname, dest, name)
    tex = next((o for o in objs if isinstance(o, unreal.Texture2D)), None) or EAL.load_asset(path)
    if tex:
        tex.set_editor_property("srgb", srgb and not normal)
        if normal:
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        EAL.save_loaded_asset(tex)
    return tex


# -------------------------------------------------------------- calibration
class Frame:
    """Maps world.json metres (east, south, up) to Unreal centimetres, measured from the importer."""

    def __init__(self, mesh):
        box = mesh.get_bounding_box()
        mn, mx = box.min, box.max
        lo, hi = [mn.x, mn.y, mn.z], [mx.x, mx.y, mx.z]
        ext = [hi[i] - lo[i] for i in range(3)]
        # calibration triangle spans 10 m east, 20 m south, 5 m up from the origin
        order = sorted(range(3), key=lambda i: ext[i])          # up(5) < east(10) < south(20)
        self.up_axis, self.east_axis, self.south_axis = order
        self.cm = ext[self.east_axis] / 10.0
        sign = lambda i: 1.0 if abs(hi[i]) >= abs(lo[i]) else -1.0
        self.e_sign, self.s_sign, self.u_sign = sign(self.east_axis), sign(self.south_axis), sign(self.up_axis)
        log(f"calibration: east->{'XYZ'[self.east_axis]}{'+' if self.e_sign > 0 else '-'}, "
            f"south->{'XYZ'[self.south_axis]}{'+' if self.s_sign > 0 else '-'}, up->{'XYZ'[self.up_axis]}"
            f"{'+' if self.u_sign > 0 else '-'}, {self.cm:.1f} units per metre")
        if self.up_axis != 2 or self.u_sign < 0:
            unreal.log_warning("[jinnistan] glTF up did not map to +Z; instance scaling may be wrong")

    def vec(self, east, south, up=0.0):
        v = [0.0, 0.0, 0.0]
        v[self.east_axis] += east * self.cm * self.e_sign
        v[self.south_axis] += south * self.cm * self.s_sign
        v[self.up_axis] += up * self.cm * self.u_sign
        return unreal.Vector(v[0], v[1], v[2])

    def yaw(self, theta):
        """Unreal yaw (deg) that turns a mesh's +east axis to direction theta (radians, CCW from east toward north)."""
        e = self.vec(1, 0)
        d = self.vec(math.cos(theta), -math.sin(theta))
        return math.degrees(math.atan2(d.y, d.x) - math.atan2(e.y, e.x))


# ---------------------------------------------------------------- materials
def new_material(name, folder=f"{GAME_ROOT}/Materials"):
    """Create a material, or empty an existing one in place (meshes and instances keep pointing at it)."""
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        mat = EAL.load_asset(path)
        if isinstance(mat, unreal.Material):
            MEL.delete_all_material_expressions(mat)
            return mat
        EAL.delete_asset(path)
    return ASSET_TOOLS.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())


WEATHER_PARAMS = (("Wetness", 0.0), ("Rain", 0.0), ("Night", 0.0), ("Dust", 0.3))


def weather_collection():
    """MPC_Weather: the one set of weather values that materials read and AJinnistanWeather writes."""
    path = f"{GAME_ROOT}/Materials/MPC_Weather"
    mpc = EAL.load_asset(path) if EAL.does_asset_exist(path) else ASSET_TOOLS.create_asset(
        "MPC_Weather", f"{GAME_ROOT}/Materials", unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    have = {str(p.get_editor_property("parameter_name")) for p in mpc.get_editor_property("scalar_parameters")}
    params = list(mpc.get_editor_property("scalar_parameters"))
    for name, val in WEATHER_PARAMS:
        if name not in have:
            p = unreal.CollectionScalarParameter()
            p.set_editor_property("parameter_name", name)
            p.set_editor_property("default_value", val)
            params.append(p)
    mpc.set_editor_property("scalar_parameters", params)
    EAL.save_loaded_asset(mpc)
    return mpc


def night_param(mat, x, y):
    """MPC_Weather.Night as a material input (falls back to a scalar parameter)."""
    try:
        return expr(mat, unreal.MaterialExpressionCollectionParameter, x, y, collection=weather_collection(), parameter_name="Night")
    except Exception as e:
        unreal.log_warning(f"[jinnistan] MPC night param: {e}")
        return expr(mat, unreal.MaterialExpressionScalarParameter, x, y, parameter_name="Night", default_value=0.0)


def expr(mat, cls, x, y, **props):
    e = MEL.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def custom(mat, x, y, code, inputs, out_type, desc):
    c = expr(mat, unreal.MaterialExpressionCustom, x, y)
    c.set_editor_property("code", code)
    c.set_editor_property("description", desc)
    c.set_editor_property("output_type", out_type)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


FACADE_HEAD = """
#ifndef JIN_HASH
#define JIN_HASH(p) frac(sin(dot((p), float2(127.1, 311.7))) * 43758.5453)
#endif
float2 cell = floor(UV0);
float2 f = frac(UV0);
f.y = 1.0 - f.y;                     // atlas tiles are upright: image top = ceiling
float fam = floor(UV1.x + 0.0005);
float seed = frac(UV1.x);
float door = floor((UV1.y + 0.0005) / 8.0) - 1.0;   // door bay (-1 = none)
float gfam = fmod(UV1.y + 0.0005, 8.0) - 1.0;
bool ground = (UV0.y < 1.0) && (gfam > -0.5);
float fi = ground ? gfam : fam;
float bases[6] = {BASES};
float counts[6] = {COUNTS};
int ii = clamp((int)(fi + 0.5), 0, 5);
float h = JIN_HASH(cell + seed * 61.7);
float layer = bases[ii] + min(counts[ii] - 1.0, floor(h * counts[ii]));
float2 o = float2(fmod(layer, PERROW), floor(layer / PERROW)) * CELL;
float2 auv = (o + PAD + f * INNER) / SIZE;
float2 g = INNER / SIZE;
float4 t = Atlas.SampleGrad(AtlasSampler, auv, ddx(UV0) * g, ddy(UV0) * g);
float m = t.a;
if (door > -0.5 && cell.y < 0.5 && abs(cell.x - door) < 0.5) {
    // the front-door bay: plain wall on the ground floor (the plain band under the windows)
    float2 fw = float2(0.3 + f.x * 0.4, 1.0 - (0.07 + (1.0 - f.y) * 0.12));
    t = Atlas.SampleGrad(AtlasSampler, (o + PAD + fw * INNER) / SIZE, ddx(UV0) * g * 0.4, ddy(UV0) * g * 0.12);
    m = 0.0;
}
float wall = 1.0 - step(0.17, m);
float glass = step(0.83, m);
float sgn = step(0.5, m) * (1.0 - glass);
float detail = saturate(1.0 - wall - sgn - glass);
float3 sc = 0.25 + 0.75 * float3(JIN_HASH(cell + seed * 3.1), JIN_HASH(cell.yx + 7.0 + seed), JIN_HASH(cell + 13.0));
// --- weathering so the wall reads as aged concrete, not a flat swatch ---
// 1) street level is grimy and fades clean upward; 2) faint vertical stain streaks per window column;
// 3) a touch of AO so frames/recesses sit darker than the open wall (adds to the relief normal).
float floorClean = saturate(cell.y / 6.0);
float grime = lerp(0.76, 1.0, floorClean);
float colStain = JIN_HASH(float2(floor(UV0.x), 17.0) + seed * 9.0);
grime *= lerp(0.88, 1.05, colStain);
float runStain = 1.0 - 0.14 * saturate(JIN_HASH(float2(floor(UV0.x), 4.0) + seed) * 2.0 - 1.0) * (1.0 - f.y);
float ao = 1.0 - 0.30 * sgn - 0.12 * detail;
float grimeAO = saturate(grime * runStain * ao);
"""


def facade_material(atlas_tex, atlas_meta):
    fams = sorted(atlas_meta["families"].values(), key=lambda f: f["index"])
    head = (FACADE_HEAD.replace("BASES", ", ".join(f"{f['base']:.1f}" for f in fams))
            .replace("COUNTS", ", ".join(f"{f['count']:.1f}" for f in fams))
            .replace("PERROW", f"{atlas_meta['perRow']:.1f}").replace("CELL", f"{atlas_meta['cell']:.1f}")
            .replace("PAD", f"{atlas_meta['pad']:.1f}").replace("INNER", f"{atlas_meta['cell'] - 2 * atlas_meta['pad']:.1f}")
            .replace("SIZE", f"{atlas_meta['size']:.1f}"))
    mat = new_material("M_Facade")
    uv0 = expr(mat, unreal.MaterialExpressionTextureCoordinate, -900, -200, coordinate_index=0)
    uv1 = expr(mat, unreal.MaterialExpressionTextureCoordinate, -900, -50, coordinate_index=1)
    vc = expr(mat, unreal.MaterialExpressionVertexColor, -900, 100)
    atlas = expr(mat, unreal.MaterialExpressionTextureObjectParameter, -900, 250, parameter_name="Atlas", texture=atlas_tex)
    night = night_param(mat, -900, 400)
    strength = expr(mat, unreal.MaterialExpressionScalarParameter, -900, 500, parameter_name="EmissiveStrength", default_value=20.0)
    F3, F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    ins = ["UV0", "UV1", "VC", "Atlas", "Night", "Strength"]
    bump = expr(mat, unreal.MaterialExpressionScalarParameter, -900, 560, parameter_name="ReliefStrength", default_value=8.5)
    ins = ["UV0", "UV1", "VC", "Atlas", "Night", "Strength", "Bump"]
    # glass windows: dark cool base so Lumen reflections dominate (mirror glass); walls keep their colour
    base = custom(mat, -400, -200, head + "return (t.rgb * (wall * VC.rgb + detail + sgn * sc)) * grimeAO + glass * float3(0.05, 0.07, 0.10);", ins, F3, "Facade colour")
    rough = custom(mat, -400, 50, head + "return lerp(0.82, 0.02, glass);", ins, F1, "Facade roughness")
    # relief normal: use the atlas mask as a height field (window frames stand proud, glass sits back)
    # so sunlight and shadow finally read the facade as 3D instead of a flat picture
    norm = custom(mat, -400, 430, head + """
float2 off = g * 0.02;                 // small step in atlas-UV space (g = cell size, defined above)
float mc = m;
float mrx = Atlas.SampleGrad(AtlasSampler, auv + float2(off.x, 0.0), ddx(UV0) * g, ddy(UV0) * g).a;
float mry = Atlas.SampleGrad(AtlasSampler, auv + float2(0.0, off.y), ddx(UV0) * g, ddy(UV0) * g).a;
// height: frames (mid mask) proud, glass (high mask) recessed, wall (low) mid
float hc = (mc > 0.83) ? -1.0 : (mc > 0.17 ? 0.6 : 0.0);
float hx = (mrx > 0.83) ? -1.0 : (mrx > 0.17 ? 0.6 : 0.0);
float hy = (mry > 0.83) ? -1.0 : (mry > 0.17 ? 0.6 : 0.0);
float2 slope = float2(hx - hc, hy - hc) * Bump;
return normalize(float3(-slope.x, slope.y, 1.0));
""", ins, F3, "Facade relief normal")
    emis = custom(mat, -400, 250, head + """
float lit = step(0.68, JIN_HASH(cell * 1.37 + seed * 17.0)) * (0.5 + 0.5 * JIN_HASH(cell + 2.3));
float3 warm = lerp(float3(1.0, 0.7, 0.4), float3(0.8, 0.9, 1.0), step(0.82, JIN_HASH(cell + 5.0)));
return Night * Strength * (glass * lit * warm * (ground ? 2.0 : 1.1) + sgn * sc * (ground ? 1.2 : 0.0));""", ins, F3, "Facade night lights")
    for c in (base, rough, emis, norm):
        for src, pin in ((uv0, "UV0"), (uv1, "UV1"), (vc, "VC"), (atlas, "Atlas"), (night, "Night"), (strength, "Strength"), (bump, "Bump")):
            MEL.connect_material_expressions(src, "", c, pin)
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(norm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(emis, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    return mat


def surface_material(c, n, r):
    """Textured ground / road / roof surfaces, tinted by vertex colour."""
    mat = new_material("M_Surface")
    uv = expr(mat, unreal.MaterialExpressionTextureCoordinate, -900, 0, coordinate_index=0)
    tc = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, -200, parameter_name="BaseColorTex", texture=c)
    tn = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 50, parameter_name="NormalTex", texture=n,
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    tr = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 300, parameter_name="RoughnessTex", texture=r,
              sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    for t in (tc, tn, tr):
        MEL.connect_material_expressions(uv, "", t, "UVs")
    vc = expr(mat, unreal.MaterialExpressionVertexColor, -600, -400)
    mul = expr(mat, unreal.MaterialExpressionMultiply, -250, -250)
    MEL.connect_material_expressions(tc, "RGB", mul, "A")
    MEL.connect_material_expressions(vc, "", mul, "B")
    rmul = expr(mat, unreal.MaterialExpressionMultiply, -250, 300)
    rk = expr(mat, unreal.MaterialExpressionScalarParameter, -600, 500, parameter_name="RoughnessScale", default_value=1.0)
    MEL.connect_material_expressions(tr, "R", rmul, "A")
    MEL.connect_material_expressions(rk, "", rmul, "B")
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rmul, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    return mat


def signs_material():
    """Shop signboards: the 4 x 16 sign atlas, slightly lit at night (Night parameter like M_Facade)."""
    tex = import_texture("signs.jpg")
    mat = new_material("M_Signs")
    t = expr(mat, unreal.MaterialExpressionTextureSampleParameter2D, -600, 0, parameter_name="Signs", texture=tex)
    night = night_param(mat, -600, 250)
    mul = expr(mat, unreal.MaterialExpressionMultiply, -300, 200)
    MEL.connect_material_expressions(t, "RGB", mul, "A")
    MEL.connect_material_expressions(night, "", mul, "B")
    rough = expr(mat, unreal.MaterialExpressionConstant, -300, 50, r=0.55)
    MEL.connect_material_property(t, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    return mat


def enable_nanite(mesh):
    """Turn Nanite on for a static mesh (API differs a little between UE 5 versions)."""
    try:
        sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
        ns = mesh.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        sub.set_nanite_settings(mesh, ns, apply_changes=True)
        return True
    except Exception:
        try:
            ns = mesh.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", True)
            mesh.set_editor_property("nanite_settings", ns)
            return True
        except Exception as e:
            unreal.log_warning(f"[jinnistan] Nanite not enabled on {mesh.get_name()}: {e}")
            return False


def complex_collision(mesh):
    body = mesh.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)


def paint_material():
    mat = new_material("M_Paint")
    vc = expr(mat, unreal.MaterialExpressionVertexColor, -500, 0)
    rough = expr(mat, unreal.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.65)
    MEL.connect_material_property(vc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    return mat


def water_material(normal_tex):
    """Open Arabian-Sea water: turbid green-teal body that brightens to sky turquoise at grazing angles
    (Fresnel), FOUR layered wave-normal scales for a living, moving surface, animated crest + patch foam,
    and a sharp low-roughness sun glint. Reflects the sky through Lumen / SSR. Pixel/normal based (the sea
    mesh is low-poly, so no vertex displacement) but tuned to read as real swell under any light."""
    mat = new_material("M_Water")
    # Karachi/Clifton water is sediment-rich: deep face is a dark green-teal, not navy blue
    deep = expr(mat, unreal.MaterialExpressionVectorParameter, -900, -260, parameter_name="DeepColor",
                default_value=unreal.LinearColor(0.006, 0.040, 0.045, 1))
    sky = expr(mat, unreal.MaterialExpressionVectorParameter, -900, -110, parameter_name="SkyColor",
               default_value=unreal.LinearColor(0.07, 0.22, 0.26, 1))
    uv = expr(mat, unreal.MaterialExpressionTextureCoordinate, -1500, 200, coordinate_index=0, u_tiling=1.0, v_tiling=1.0)

    def wave(scale, sx, sy, y, strength):
        sc = expr(mat, unreal.MaterialExpressionMultiply, -1300, y, const_a=0.0)
        kk = expr(mat, unreal.MaterialExpressionConstant, -1450, y + 60, r=scale)
        MEL.connect_material_expressions(uv, "", sc, "A")
        MEL.connect_material_expressions(kk, "", sc, "B")
        pan = expr(mat, unreal.MaterialExpressionPanner, -1120, y, speed_x=sx, speed_y=sy)
        MEL.connect_material_expressions(sc, "", pan, "Coordinate")
        n = expr(mat, unreal.MaterialExpressionTextureSample, -950, y, texture=normal_tex,
                 sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        MEL.connect_material_expressions(pan, "", n, "UVs")
        ms = expr(mat, unreal.MaterialExpressionMultiply, -760, y, const_b=strength)
        MEL.connect_material_expressions(n, "RGB", ms, "A")
        return ms

    w1 = wave(1.0, 0.012, 0.007, 0, 1.6)        # long swell (strong so waves read in flat/overcast light)
    w2 = wave(3.5, -0.018, 0.011, 200, 1.1)     # mid chop (counter-moving -> interference, never a flat loop)
    w3 = wave(11.0, 0.035, -0.028, 400, 0.6)    # fine ripples
    w4 = wave(34.0, -0.06, 0.045, 600, 0.3)     # micro sparkle (sun glitter on tiny facets)
    a1 = expr(mat, unreal.MaterialExpressionAdd, -560, 100)
    MEL.connect_material_expressions(w1, "", a1, "A")
    MEL.connect_material_expressions(w2, "", a1, "B")
    a2 = expr(mat, unreal.MaterialExpressionAdd, -480, 150)
    MEL.connect_material_expressions(a1, "", a2, "A")
    MEL.connect_material_expressions(w3, "", a2, "B")
    a3 = expr(mat, unreal.MaterialExpressionAdd, -400, 200)
    MEL.connect_material_expressions(a2, "", a3, "A")
    MEL.connect_material_expressions(w4, "", a3, "B")
    nrm = expr(mat, unreal.MaterialExpressionNormalize, -280, 150)
    MEL.connect_material_expressions(a3, "", nrm, "VectorInput")

    fres = expr(mat, unreal.MaterialExpressionFresnel, -620, -180, exponent=5.0, base_reflect_fraction=0.02)
    MEL.connect_material_expressions(nrm, "", fres, "Normal")
    water_col = expr(mat, unreal.MaterialExpressionLinearInterpolate, -400, -180)
    MEL.connect_material_expressions(deep, "", water_col, "A")
    MEL.connect_material_expressions(sky, "", water_col, "B")
    MEL.connect_material_expressions(fres, "", water_col, "Alpha")

    # ---- foam: slow drifting patch noise + crest steepness, sharpened into white caps ----
    fscale = expr(mat, unreal.MaterialExpressionMultiply, -1300, 850, const_b=0.5)
    MEL.connect_material_expressions(uv, "", fscale, "A")
    fpan = expr(mat, unreal.MaterialExpressionPanner, -1120, 850, speed_x=0.01, speed_y=0.006)
    MEL.connect_material_expressions(fscale, "", fpan, "Coordinate")
    # the texture is compressed as a normal map, so it must be sampled as one (R is -1..1): remap to 0..1 for the power
    ftex = expr(mat, unreal.MaterialExpressionTextureSample, -950, 850, texture=normal_tex,
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MEL.connect_material_expressions(fpan, "", ftex, "UVs")
    fhalf = expr(mat, unreal.MaterialExpressionMultiply, -860, 900, const_b=0.5)
    MEL.connect_material_expressions(ftex, "R", fhalf, "A")
    f01 = expr(mat, unreal.MaterialExpressionAdd, -810, 900, const_b=0.5)
    MEL.connect_material_expressions(fhalf, "", f01, "A")
    fsharp = expr(mat, unreal.MaterialExpressionPower, -760, 850, const_exponent=4.0)
    MEL.connect_material_expressions(f01, "", fsharp, "Base")
    # crest steepness: where the combined wave normal tilts away from straight up (nrm.z small)
    nz = expr(mat, unreal.MaterialExpressionComponentMask, -200, 320, r=False, g=False, b=True, a=False)
    MEL.connect_material_expressions(nrm, "", nz, "")
    steep = expr(mat, unreal.MaterialExpressionOneMinus, -60, 320)
    MEL.connect_material_expressions(nz, "", steep, "")
    steepk = expr(mat, unreal.MaterialExpressionMultiply, 80, 320, const_b=5.0)
    MEL.connect_material_expressions(steep, "", steepk, "A")
    fsum = expr(mat, unreal.MaterialExpressionAdd, 240, 700)
    MEL.connect_material_expressions(fsharp, "", fsum, "A")
    MEL.connect_material_expressions(steepk, "", fsum, "B")
    fmask = expr(mat, unreal.MaterialExpressionSaturate, 400, 700)
    MEL.connect_material_expressions(fsum, "", fmask, "")
    famt = expr(mat, unreal.MaterialExpressionMultiply, 560, 700, const_b=0.7)
    MEL.connect_material_expressions(fmask, "", famt, "A")
    foamcol = expr(mat, unreal.MaterialExpressionConstant3Vector, 400, 520, constant=unreal.LinearColor(0.60, 0.66, 0.64, 1))
    base = expr(mat, unreal.MaterialExpressionLinearInterpolate, 720, 300)
    MEL.connect_material_expressions(water_col, "", base, "A")
    MEL.connect_material_expressions(foamcol, "", base, "B")
    MEL.connect_material_expressions(famt, "", base, "Alpha")

    # glassy water glint, but foam is matte -> roughness rises with foam
    rough = expr(mat, unreal.MaterialExpressionLinearInterpolate, 720, 480, const_a=0.02, const_b=0.55)
    MEL.connect_material_expressions(fmask, "", rough, "Alpha")
    spec = expr(mat, unreal.MaterialExpressionConstant, 720, 560, r=1.0)
    metal = expr(mat, unreal.MaterialExpressionConstant, 720, 620, r=0.0)
    MEL.connect_material_property(base, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(nrm, "", unreal.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    MEL.connect_material_property(metal, "", unreal.MaterialProperty.MP_METALLIC)
    MEL.recompile_material(mat)
    return mat

def surf_material():
    mat = new_material("M_Surf")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    uv = expr(mat, unreal.MaterialExpressionTextureCoordinate, -900, 0, coordinate_index=0)
    time = expr(mat, unreal.MaterialExpressionTime, -900, 150)
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, -900, 300)
    ins = ["UV", "T", "WP"]
    head = """
float d = UV.x;                                   // metres from the shoreline
float n = frac(sin(dot(floor(WP.xy / 900.0), float2(12.9898, 78.233))) * 43758.5453);
float wave = sin(d * 0.32 + T * 1.3 + n * 6.0);
float foam = smoothstep(0.75, 1.0, wave) * (1.0 - smoothstep(3.0, 26.0, d));
foam = max(foam, (1.0 - smoothstep(0.0, 3.5, d)) * 0.9);
"""
    F3, F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    col = custom(mat, -450, 0, head + "return lerp(float3(0.04, 0.22, 0.22), float3(0.85, 0.88, 0.85), foam);", ins, F3, "Surf colour")
    op = custom(mat, -450, 250, head + "return (1.0 - smoothstep(8.0, 36.0, d)) * 0.8 + foam * 0.2;", ins, F1, "Surf opacity")
    for c in (col, op):
        MEL.connect_material_expressions(uv, "", c, "UV")
        MEL.connect_material_expressions(time, "", c, "T")
        MEL.connect_material_expressions(wp, "", c, "WP")
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    return mat


def ground_material(c, n):
    """Dusty land under everything, world-aligned 8 m texture with large-scale variation."""
    mat = new_material("M_Ground")
    wp = expr(mat, unreal.MaterialExpressionWorldPosition, -1100, 0)
    mask = expr(mat, unreal.MaterialExpressionComponentMask, -900, 0, r=True, g=True, b=False, a=False)
    MEL.connect_material_expressions(wp, "", mask, "")
    div = expr(mat, unreal.MaterialExpressionDivide, -700, 0)
    k = expr(mat, unreal.MaterialExpressionConstant, -900, 150, r=800.0)
    MEL.connect_material_expressions(mask, "", div, "A")
    MEL.connect_material_expressions(k, "", div, "B")
    tc = expr(mat, unreal.MaterialExpressionTextureSample, -450, -100, texture=c)
    tn = expr(mat, unreal.MaterialExpressionTextureSample, -450, 200, texture=n, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    MEL.connect_material_expressions(div, "", tc, "UVs")
    MEL.connect_material_expressions(div, "", tn, "UVs")
    MEL.connect_material_property(tc, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(tn, "RGB", unreal.MaterialProperty.MP_NORMAL)
    rough = expr(mat, unreal.MaterialExpressionConstant, -300, 350, r=0.95)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(mat)
    return mat


def instance(name, parent, textures=None, scalars=None):
    folder = f"{GAME_ROOT}/Materials/Instances"
    path = f"{folder}/{name}"
    if EAL.does_asset_exist(path):
        EAL.delete_asset(path)
    mi = ASSET_TOOLS.create_asset(name, folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, v in (textures or {}).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    EAL.save_loaded_asset(mi)
    return mi


def foliage_material(name, tex, subsurface, wind=0.0, clip=0.33):
    """Masked, two-sided foliage: alpha-cut leaves/blades, soft sub-surface so the sun glows through,
    optional SimpleGrassWind so the canopy and grass sway (Unreal's own foliage shading)."""
    mat = new_material(name)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("opacity_mask_clip_value", clip)
    foliage_sm = False
    try:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
        foliage_sm = True
    except Exception as e:
        unreal.log_warning(f"[jinnistan] two-sided-foliage shading unavailable, using masked lit: {e}")
    ts = expr(mat, unreal.MaterialExpressionTextureSample, -520, 0, texture=tex)
    MEL.connect_material_property(ts, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(ts, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    if foliage_sm:
        try:
            ss = expr(mat, unreal.MaterialExpressionConstant3Vector, -520, 300, constant=unreal.LinearColor(*subsurface))
            MEL.connect_material_property(ss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        except Exception as e:
            unreal.log_warning(f"[jinnistan] subsurface skipped: {e}")
    rough = expr(mat, unreal.MaterialExpressionConstant, -520, 470, r=0.62)
    MEL.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    if wind > 0:
        try:
            fn = EAL.load_asset("/Engine/Functions/Engine_MaterialFunctions02/WorldPositionOffset/SimpleGrassWind")
            call = expr(mat, unreal.MaterialExpressionMaterialFunctionCall, -300, 640)
            call.set_editor_property("material_function", fn)
            wi = expr(mat, unreal.MaterialExpressionConstant, -520, 640, r=wind)
            MEL.connect_material_expressions(wi, "", call, "WindIntensity")
            MEL.connect_material_property(call, "", unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
        except Exception as e:
            unreal.log_warning(f"[jinnistan] grass wind skipped: {e}")
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def apply_foliage(mesh, mat, token):
    """Point every material slot whose name mentions `token` (leaves/fronds/grass) at the foliage material.
    Falls back to matching common leaf names, and as a last resort any non-bark slot, so a re-exported
    mesh that renames its slots can never leave the canopy on the white default material."""
    if not mesh:
        return
    tokens = (token, "foliage", "leaf", "leaves", "frond", "canopy", "blade", "grass")
    slots = list(mesh.get_editor_property("static_materials"))
    matched = False
    for i, sm in enumerate(slots):
        name = str(sm.get_editor_property("material_slot_name")).lower()
        if any(t in name for t in tokens):
            mesh.set_material(i, mat); matched = True
    if not matched:   # no leaf-looking slot name: apply to every slot that isn't bark/trunk/wood
        for i, sm in enumerate(slots):
            name = str(sm.get_editor_property("material_slot_name")).lower()
            if not any(b in name for b in ("bark", "trunk", "wood", "stem")):
                mesh.set_material(i, mat)
    EAL.save_loaded_asset(mesh)


def build_materials(world):
    log("textures")
    tex = {}
    for s in ("asphalt", "concrete", "paving", "grass", "sand", "dirt", "gravel"):
        tex[s] = (import_texture(f"{s}_c.jpg"), import_texture(f"{s}_n.jpg", normal=True), import_texture(f"{s}_r.jpg", srgb=False))
    water_n = import_texture("water_n.jpg", normal=True)
    atlas = import_texture("T_FacadeAtlas.png")
    atlas.set_editor_property("srgb", True)
    log("materials")
    surface = surface_material(*tex["asphalt"])
    mats = {}
    for s, (c, n, r) in tex.items():
        mats[s] = instance(f"MI_{s.capitalize()}", surface, {"BaseColorTex": c, "NormalTex": n, "RoughnessTex": r})
    mats["roof"] = mats["trim"] = mats["concrete"]
    mats["facade"] = facade_material(atlas, world["facadeAtlas"])
    paint = paint_material()
    mats["marking"] = instance("MI_Marking", paint, scalars={"Roughness": 0.7})
    mats["prop"] = mats["metal"] = mats["lamp"] = instance("MI_Prop", paint, scalars={"Roughness": 0.55})
    mats["wire"] = instance("MI_Wire", paint, scalars={"Roughness": 0.6})       # overhead cables (dark vertex colour)
    mats["water"] = water_material(water_n)
    mats["surf"] = surf_material()
    tleaf = import_texture("leaves.png"); tleaf.set_editor_property("srgb", True)
    tgrass = import_texture("grass.png"); tgrass.set_editor_property("srgb", True)
    mats["__foliage"] = foliage_material("M_Foliage", tleaf, (0.09, 0.26, 0.05, 1.0), wind=0.35)
    mats["__foliagegrass"] = foliage_material("M_FoliageGrass", tgrass, (0.11, 0.30, 0.06, 1.0), wind=0.85, clip=0.3)
    mats["__ground"] = ground_material(tex["dirt"][0], tex["dirt"][1])
    return mats


def assign_materials(mesh, mats):
    changed = False
    for i, sm in enumerate(mesh.get_editor_property("static_materials")):
        slot = str(sm.get_editor_property("material_slot_name")).lower()
        cur = sm.get_editor_property("material_interface")
        key = slot if slot in mats else (cur.get_name().lower().replace("mi_", "").replace("m_", "") if cur else "")
        for name in mats:
            if not name.startswith("__") and (key == name or key.startswith(name + "_") or key.endswith("_" + name)):
                mesh.set_material(i, mats[name])
                changed = True
                break
        else:
            unreal.log_warning(f"[jinnistan] {mesh.get_name()}: no material for slot '{slot}'")
    body = mesh.get_editor_property("body_setup")
    if body:
        body.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    return changed


# -------------------------------------------------------------------- level
def tune_instances(comp, label):
    """Draw distance and shadow casting per instance group (see CULL_M / NO_SHADOW)."""
    end = CULL_M.get(label)
    if end:
        try:
            comp.set_cull_distances(int(end * 70), int(end * 100))   # fade out over the last 30 %
        except Exception as e:
            unreal.log_warning(f"[jinnistan] cull {label}: {e}")
    if label in NO_SHADOW:
        comp.set_cast_shadow(False)


def always_loaded(actor):
    """World Partition: keep this actor loaded everywhere (sea, far roads, landmarks on the skyline)."""
    for fn in (lambda: actor.set_is_spatially_loaded(False),
               lambda: actor.set_editor_property("is_spatially_loaded", False),
               lambda: actor.set_editor_property("b_is_spatially_loaded", False)):
        try:
            fn()
            return True
        except Exception:
            continue
    unreal.log_warning(f"[jinnistan] could not mark {actor.get_actor_label()} always-loaded")
    return False


def configure_streaming(loading_range_m=1200, cell_m=400):
    """Runtime grid: cells of `cell_m`, loaded within `loading_range_m` of the player (property names vary
    across UE 5 versions, so this tries the known layouts and logs what it changed)."""
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    try:
        wp = world.get_world_settings().get_editor_property("world_partition")
        rh = wp.get_editor_property("runtime_hash")
    except Exception as e:
        unreal.log_warning(f"[jinnistan] no world partition settings: {e}")
        return
    log(f"runtime hash: {rh.get_class().get_name()}")
    done = False
    for list_name in ("streaming_grids", "grids"):                         # WorldPartitionRuntimeSpatialHash
        try:
            grids = list(rh.get_editor_property(list_name))
        except Exception:
            continue
        for g in grids:
            for k, v in (("cell_size", cell_m * 100), ("loading_range", loading_range_m * 100)):
                try:
                    g.set_editor_property(k, v)
                    done = True
                except Exception:
                    pass
        try:
            rh.set_editor_property(list_name, grids)
        except Exception:
            pass
    try:                                                                   # WorldPartitionRuntimeHashSet (UE 5.4+)
        parts = list(rh.get_editor_property("runtime_partitions"))
        for rp in parts:
            layer = rp.get_editor_property("main_layer")
            for k, v in (("cell_size", cell_m * 100), ("loading_range", loading_range_m * 100)):
                try:
                    layer.set_editor_property(k, v)
                    done = True
                except Exception:
                    pass
            rp.set_editor_property("main_layer", layer)
        rh.set_editor_property("runtime_partitions", parts)
    except Exception:
        pass
    log(f"streaming grid {'set' if done else 'left at defaults'}: {cell_m} m cells, {loading_range_m} m range")


def actor_subsystem():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def add_hism(host, mesh, label):
    """Add a HierarchicalInstancedStaticMeshComponent to `host` that survives saving."""
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    root = sds.k2_gather_subobject_data_for_instance(host)[0]
    params = unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent,
                                          blueprint_context=None)
    handle, fail = sds.add_new_subobject(params)
    if str(fail):
        raise RuntimeError(f"could not add HISM for {label}: {fail}")
    try:
        sds.rename_subobject(handle, unreal.Text(label))
    except Exception:
        pass
    data = unreal.SubobjectDataBlueprintFunctionLibrary.get_data(handle)
    comp = unreal.SubobjectDataBlueprintFunctionLibrary.get_object(data)
    comp.set_static_mesh(mesh)
    return comp


def place_instances(frame, props, inst, extra_meshes=None, extra_inst=None):
    """Instanced trees / props / details, one host actor per CELL_M cell so World Partition streams them."""
    eas = actor_subsystem()

    def tf(east, south, up, yaw, sx, sy, sz):
        return (east, south, unreal.Transform(location=frame.vec(east, south, up),
                                              rotation=unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw),
                                              scale=unreal.Vector(sx, sy, sz)))

    groups = {
        "Trees": (props["SM_Tree"], [tf(e, s, 0, seed * 360, h * (1.15 + (seed * 7.3 % 1) * 0.45), h * (1.15 + (seed * 7.3 % 1) * 0.45), h)
                                    for e, s, h, seed in inst["tree"]]),
        "Palms": (props["SM_Palm"], [tf(e, s, 0, seed * 360, h, h, h) for e, s, h, seed in inst["palm"]]),
        "Bushes": (props.get("SM_Bush"), [tf(e, s, 0, seed * 360, h, h, h) for e, s, h, seed in inst.get("bush", [])]),
        "Grass": (props.get("SM_Grass"), [tf(e, s, 0, seed * 360, h * (0.8 + (seed * 5.1 % 1) * 0.5), h * (0.8 + (seed * 5.1 % 1) * 0.5), h) for e, s, h, seed in inst.get("grass", [])]),
        "StreetLights": (props["SM_StreetLight"], [tf(e, s, 0, frame.yaw(yaw), 1, 1, 1) for e, s, yaw in inst["light"]]),
    }
    for c, name in enumerate(("SM_Tank_Black", "SM_Tank_Blue", "SM_Tank_White")):
        groups[f"Tanks{c}"] = (props[name], [tf(e, s, y, 0, r, r, h) for e, s, y, r, h, col in inst["tank"] if col == c])
    # TRELLIS street props and facade details (export_extras.py): [east, south, up, yaw]
    for name, rel in (extra_meshes or {}).items():
        mesh = props.get(Path(rel).stem)
        items = (extra_inst or {}).get(name, [])
        if name == "street-light":
            continue                      # same mesh as SM_StreetLight above
        groups[Path(rel).stem[3:]] = (mesh, [tf(e, s, y, frame.yaw(yaw), 1, 1, 1) for e, s, y, yaw in items])
    cells = {}
    for label, (mesh, items) in groups.items():
        if not items or mesh is None:
            continue
        for e, s_, t in items:
            cells.setdefault((math.floor(e / CELL_M), math.floor(s_ / CELL_M)), {}).setdefault(label, (mesh, []))[1].append(t)
        log(f"{label}: {len(items):,} instances")
    with unreal.ScopedSlowTask(len(cells), "Jinnistan: trees, props and details per cell") as task:
        task.make_dialog(True)
        for (cx, cz), per in sorted(cells.items()):
            task.enter_progress_frame(1)
            host = eas.spawn_actor_from_class(unreal.StaticMeshActor, frame.vec((cx + 0.5) * CELL_M, (cz + 0.5) * CELL_M, 0))
            host.set_actor_label(f"Props_{cx}_{cz}")
            host.set_folder_path("Jinnistan/Props")
            for label, (mesh, tfs) in per.items():
                comp = add_hism(host, mesh, label)
                tune_instances(comp, label)
                try:
                    comp.add_instances(tfs, False, True)       # world-space transforms (UE 5.1+)
                except TypeError:
                    loc = host.get_actor_location()            # older API: make them relative to the host
                    comp.add_instances([unreal.Transform(t.translation - loc, t.rotation.rotator(), t.scale3d) for t in tfs], False)
    log(f"instances in {len(cells)} streaming cells")


def lighting(frame, saddar):
    """Golden-hour sun from the south-west, physical sky, Lumen-friendly sky light, haze, clouds."""
    eas = actor_subsystem()
    az, el = math.radians(248), math.radians(28)
    to_sun = frame.vec(math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), 0)  # (east, south)
    to_sun = unreal.Vector(to_sun.x, to_sun.y, 0)
    # direction the light travels = -to_sun, tilted down by the elevation
    yaw = math.degrees(math.atan2(-to_sun.y, -to_sun.x))
    sun = eas.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(roll=0.0, pitch=-math.degrees(el), yaw=yaw))
    sun.set_actor_label("Sun")
    lc = sun.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("atmosphere_sun_light", True)
    lc.set_intensity(9.0)
    lc.set_light_color(unreal.LinearColor(1.0, 0.86, 0.7, 1.0))
    eas.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0)).set_actor_label("SkyAtmosphere")
    sky = eas.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 1000))
    sky.set_actor_label("SkyLight")
    slc = sky.get_component_by_class(unreal.SkyLightComponent)
    slc.set_mobility(unreal.ComponentMobility.MOVABLE)
    slc.set_editor_property("real_time_capture", True)
    fog = eas.spawn_actor_from_class(unreal.ExponentialHeightFog, unreal.Vector(0, 0, 0))
    fog.set_actor_label("Haze")
    fc = fog.get_component_by_class(unreal.ExponentialHeightFogComponent)
    fc.set_editor_property("fog_density", 0.006)
    fc.set_editor_property("fog_height_falloff", 0.15)
    for prop in ("fog_inscattering_luminance", "fog_inscattering_color"):  # renamed in UE 5.1
        try:
            fc.set_editor_property(prop, unreal.LinearColor(0.8, 0.7, 0.55, 1))
            break
        except Exception:
            continue
    try:
        eas.spawn_actor_from_class(unreal.VolumetricCloud, unreal.Vector(0, 0, 0)).set_actor_label("Clouds")
    except Exception:
        pass
    ppv = eas.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label("PostProcess")
    ppv.set_editor_property("unbound", True)
    start = eas.spawn_actor_from_class(unreal.PlayerStart, frame.vec(saddar[0], saddar[1], 2.0))
    start.set_actor_label("PlayerStart_Saddar")


def main():
    world = json.loads((EXPORT / "world.json").read_text())
    log(f"export folder {EXPORT}")

    with unreal.ScopedSlowTask(4, "Jinnistan: preparing") as task:
        task.make_dialog(True)
        task.enter_progress_frame(1, "Calibration")
        cal = import_mesh(EXPORT / "props" / "SM_Calibration.glb", f"{GAME_ROOT}/Props", "SM_Calibration")
        frame = Frame(cal)
        task.enter_progress_frame(1, "Materials")
        mats = build_materials(world)
        task.enter_progress_frame(1, "Props")
        props = {}
        for f in sorted((EXPORT / "props").glob("SM_*.glb")):
            if f.stem != "SM_Calibration":
                props[f.stem] = import_mesh(f, f"{GAME_ROOT}/Props", f.stem)
                if NANITE and props[f.stem] and f.stem not in ("SM_Ground", "SM_Tree", "SM_Palm", "SM_Bush", "SM_Grass"):
                    enable_nanite(props[f.stem])          # instanced Nanite: cheap per-cluster culling
        for fstem in ("SM_Tree", "SM_Bush"):
            apply_foliage(props.get(fstem), mats["__foliage"], "foliage")
        apply_foliage(props.get("SM_Grass"), mats["__foliagegrass"], "foliagegrass")
        task.enter_progress_frame(1, "Level")
        les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        if EAL.does_asset_exist(LEVEL_PATH):
            les.load_level("/Engine/Maps/Templates/Template_Default")  # can't delete the open level
            EAL.delete_asset(LEVEL_PATH)
        try:
            ok = les.new_level(LEVEL_PATH, True)            # World Partition level (UE 5.1+)
        except TypeError:
            ok = les.new_level(LEVEL_PATH)
        if not ok:
            raise RuntimeError(f"could not create {LEVEL_PATH}")

    configure_streaming()
    chunks = [c for c in world["chunks"] if "file" in c and (not ONLY_REGIONS or set(c["regions"]) & set(ONLY_REGIONS))]
    if MAX_CHUNKS:
        chunks = chunks[:MAX_CHUNKS]
    tiles = world["tiles"] if IMPORT_TILES else []
    eas = actor_subsystem()
    with unreal.ScopedSlowTask(len(chunks) + len(tiles), "Jinnistan: importing the map") as task:
        task.make_dialog(True)
        for kind, items, folder in (("Chunks", chunks, f"{GAME_ROOT}/World/Chunks"), ("Tiles", tiles, f"{GAME_ROOT}/World/Tiles")):
            for i, c in enumerate(items):
                if task.should_cancel():
                    break
                task.enter_progress_frame(1, f"{kind} {i + 1}/{len(items)}")
                name = Path(c["file"]).stem
                mesh = import_mesh(EXPORT / c["file"], folder, name)
                if not mesh:
                    continue
                assign_materials(mesh, mats)
                if NANITE and kind == "Chunks":
                    enable_nanite(mesh)
                a = eas.spawn_actor_from_object(mesh, frame.vec(c["east"], c["south"], 0))
                a.set_actor_label(name)
                a.set_folder_path(f"Jinnistan/{kind}")
                if kind == "Tiles":
                    always_loaded(a)               # sea and far roads: light, and needed for the horizon
                if (i + 1) % 50 == 0:
                    EAL.save_directory(folder, only_if_is_dirty=True, recursive=False)

    # ground: 80 km of dusty land under everything, open over the underpass trenches (SM_Ground)
    gmesh = props.get("SM_Ground")
    if gmesh:
        complex_collision(gmesh)
        g = eas.spawn_actor_from_object(gmesh, frame.vec(0, 0, 0))
    else:
        g = eas.spawn_actor_from_object(EAL.load_asset("/Engine/BasicShapes/Plane"), unreal.Vector(0, 0, -5))
        g.set_actor_scale3d(unreal.Vector(80000, 80000, 1))   # the plane is 1 m: 80 km of land
    g.set_actor_label("Ground")
    always_loaded(g)
    g.set_folder_path("Jinnistan")
    g.get_component_by_class(unreal.StaticMeshComponent).set_material(0, mats["__ground"])

    inst = world["instances"]
    if ONLY_REGIONS or MAX_CHUNKS:  # keep instances near the imported chunks only
        cs = world["grid"]["chunkSize"]
        keep = {(int(c["east"] // cs), int(c["south"] // cs)) for c in chunks}
        inst = {k: [v for v in vs if (int(v[0] // cs), int(v[1] // cs)) in keep] for k, vs in inst.items()}
    place_instances(frame, props, inst, world.get("propMeshes"), world.get("props"))

    # shop signboards: one mesh per chunk, shared material
    signs = world.get("signs", [])
    if signs:
        m_signs = signs_material()
        with unreal.ScopedSlowTask(len(signs), "Jinnistan: shop signs") as task:
            task.make_dialog(True)
            for s in signs:
                task.enter_progress_frame(1)
                name = Path(s["file"]).stem
                mesh = import_mesh(EXPORT / s["file"], f"{GAME_ROOT}/World/Signs", name)
                if not mesh:
                    continue
                for i in range(len(mesh.get_editor_property("static_materials"))):
                    mesh.set_material(i, m_signs)
                a = eas.spawn_actor_from_object(mesh, frame.vec(s["east"], s["south"], 0))
                a.set_actor_label(name)
                a.set_folder_path("Jinnistan/Signs")
                sc = a.get_component_by_class(unreal.StaticMeshComponent)
                sc.set_editor_property("ld_max_draw_distance", SIGN_DRAW_M * 100.0)
                sc.set_cast_shadow(False)
        log(f"signs: {sum(s['count'] for s in signs):,} boards in {len(signs)} meshes")

    # hero set pieces and landmarks (Mazar-e-Quaid, Empress Market, Burns Road blocks)
    for sp in world.get("setpieces", []):
        name = Path(sp["file"]).stem
        mesh = import_mesh(EXPORT / sp["file"], f"{GAME_ROOT}/World/SetPieces", name)
        if not mesh:
            continue
        complex_collision(mesh)
        if NANITE:
            enable_nanite(mesh)
        a = eas.spawn_actor_from_object(mesh, frame.vec(sp["east"], sp["south"], sp["y"]))
        a.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=frame.yaw(sp["yaw"])), False)
        a.set_actor_label(f"{'Landmark' if sp['landmark'] else 'SetPiece'}_{sp['id']}")
        if sp["landmark"]:
            always_loaded(a)                       # Mazar-e-Quaid / Empress Market stay on the skyline
        a.set_folder_path("Jinnistan/SetPieces")
        log(f"set piece {sp['id']} placed")

    saddar = next((r["center"] for r in world["regions"] if r["id"] == "karachi-saddar"), [0, 0])
    # start on a Saddar pavement (a street light near the centre), cars parked on the road beside it
    lights = inst.get("light", [])
    if lights:
        e0, s0, yaw0 = min(lights, key=lambda l: (l[0] - saddar[0]) ** 2 + (l[1] - saddar[1]) ** 2)
        road_e, road_s = e0 + math.cos(yaw0) * 4.5, s0 - math.sin(yaw0) * 4.5     # yaw points at the road
        saddar = [e0 + math.cos(yaw0 + math.pi / 2) * 1.5, s0 - math.sin(yaw0 + math.pi / 2) * 1.5]
        if SPAWN_CARS:
            along = yaw0 + math.pi / 2
            for k, bp in enumerate(("/Game/VehicleTemplate/Blueprints/SportsCar/BP_VehicleAdvSportsCar",
                                    "/Game/VehicleTemplate/Blueprints/OffroadCar/BP_VehicleAdvOffroadCar")):
                cls = EAL.load_blueprint_class(bp)
                if not cls:
                    unreal.log_warning(f"[jinnistan] vehicle blueprint missing: {bp}")
                    continue
                off = (k * 2 - 1) * 6.0
                car = eas.spawn_actor_from_class(cls, frame.vec(road_e + math.cos(along) * off, road_s - math.sin(along) * off, 0.6))
                car.set_actor_rotation(unreal.Rotator(roll=0.0, pitch=0.0, yaw=frame.yaw(along)), False)
                car.set_actor_label(f"Car_{bp.rsplit('_', 1)[-1]}")
                car.set_folder_path("Jinnistan/Cars")
    lighting(frame, saddar)
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    EAL.save_directory(GAME_ROOT, only_if_is_dirty=True, recursive=True)
    cam = frame.vec(saddar[0] - 400, saddar[1] + 500, 350)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(cam, unreal.Rotator(roll=0.0, pitch=-30.0, yaw=frame.yaw(math.radians(50))))
    # a few screenshots for review (Saved/Screenshots): overview, Saddar street, Mazar-e-Quaid
    shots = [("overview", frame.vec(saddar[0] - 900, saddar[1] + 1100, 650), -28.0, 50)]
    mazar = next((sp for sp in world.get("setpieces", []) if sp["id"] == "mazar-e-quaid"), None)
    if mazar:
        shots.append(("mazar", frame.vec(mazar["east"] - 160, mazar["south"] + 140, 40), -8.0, 40))
    shots.append(("street", frame.vec(saddar[0], saddar[1], 1.7), -2.0, 30))
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    for name, cam, pitch, yaw in shots:
        ues.set_level_viewport_camera_info(cam, unreal.Rotator(roll=0.0, pitch=pitch, yaw=frame.yaw(math.radians(yaw))))
        unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, f"jinnistan_{name}.png")
    log(f"done: {len(chunks)} chunks, {len(tiles)} tiles. Level saved at {LEVEL_PATH}. {world['credit']}")


if __name__ == "__main__":
    main()
