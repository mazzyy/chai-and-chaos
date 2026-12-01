"""Rebuild only the materials we changed (water, facade, signs, surf, rain, road surface) IN PLACE in the
existing L_KarachiCity level -- no chunk re-import, so it's fast and leaves the hero buildings/Mazar and
all placed props untouched. Meshes keep pointing at the same material assets, which now have the deeper
facade grime/relief, the richer sea (foam + Karachi colour + sparkle), and the 2-layer rain curtain."""
import os, sys, json
from pathlib import Path
import unreal

REPO = Path("/Users/soomro/Desktop/Projects/GTA Pakistan")
os.environ["JINNISTAN_FORCE"] = "1"
os.environ["JINNISTAN_UNREAL_EXPORT"] = str(REPO / "build" / "unreal")
sys.path.insert(0, str(REPO / "tools" / "unreal"))
import import_world as iw
import look_upgrade as lu
import weather_setup as ws

EAL = unreal.EditorAssetLibrary
def log(m): unreal.log(f"[upgrade-look] {m}")

les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
world = json.loads((iw.EXPORT / "world.json").read_text())

# --- sea: richer water + shoreline surf ---
water_n = iw.import_texture("water_n.jpg", normal=True)
EAL.save_loaded_asset(iw.water_material(water_n)); log("M_Water rebuilt (foam + Karachi colour + 4 waves)")
EAL.save_loaded_asset(iw.surf_material());        log("M_Surf rebuilt")

# --- buildings: deeper relief + street grime (facade) and night signs ---
atlas = iw.import_texture("T_FacadeAtlas.png")
EAL.save_loaded_asset(iw.facade_material(atlas, world["facadeAtlas"])); log("M_Facade rebuilt (grime + relief 8.5)")
EAL.save_loaded_asset(iw.signs_material()); log("M_Signs rebuilt")

# --- rain curtain (2 layers) ---
mpc = iw.weather_collection()
ws.rain_material(mpc); log("M_Rain rebuilt (near+far streaks)")

# --- road/ground surface keeps wetness+puddles (unchanged code, rebuild to be safe) ---
lu.rebuild_surface(mpc); log("M_Surface rebuilt")

EAL.save_directory(f"{iw.GAME_ROOT}/Materials", only_if_is_dirty=True, recursive=True)
log("DONE: materials saved")
