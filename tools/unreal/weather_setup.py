"""Weather + time of day for L_Karachi. Run INSIDE the Unreal editor (after the C++ module with
AJinnistanWeather has been built):  Tools > Execute Python Script...  ->  this file.  Safe to re-run.

  1. MPC_Weather gets every weather value (Wetness, Rain, Night, Dust)
  2. M_Facade and M_Signs are rebuilt in place to read MPC_Weather.Night (lit windows / signs at night)
  3. M_Rain: a translucent rain curtain material (falling streaks, strength = MPC_Weather.Rain)
  4. one AJinnistanWeather actor in the level (moves the sun, drives the MPC, carries the rain)

In play: T = time speed (1x / 30x / paused), Y = rain on/off, E = get in / out of a car.
"""
import json
import os
import sys
from pathlib import Path

import unreal

HERE = Path(__file__).resolve().parent
os.environ.setdefault("JINNISTAN_UNREAL_EXPORT", str(HERE.parents[1] / "build" / "unreal"))
sys.path.insert(0, str(HERE))
import import_world as iw  # noqa: E402  (its main() only runs when executed directly)

EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def log(msg):
    unreal.log(f"[jinnistan-weather] {msg}")


def rain_material(mpc):
    mat = iw.new_material("M_Rain")
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    noise_tex = EAL.load_asset("/Engine/EngineMaterials/Good64x64TilingNoiseHighFreq")

    def layer(utile, vtile, speed, exponent, y):
        uv = iw.expr(mat, unreal.MaterialExpressionTextureCoordinate, -900, y, coordinate_index=0, u_tiling=utile, v_tiling=vtile)
        pan = iw.expr(mat, unreal.MaterialExpressionPanner, -700, y, speed_x=0.0, speed_y=speed)
        MEL.connect_material_expressions(uv, "", pan, "Coordinate")
        tex = iw.expr(mat, unreal.MaterialExpressionTextureSample, -500, y, texture=noise_tex)
        MEL.connect_material_expressions(pan, "", tex, "UVs")
        p = iw.expr(mat, unreal.MaterialExpressionPower, -300, y, const_exponent=exponent)
        MEL.connect_material_expressions(tex, "R", p, "Base")
        return p

    near = layer(90.0, 3.0, -2.6, 7.0, 0)      # bold foreground streaks
    far = layer(150.0, 4.5, -3.8, 9.0, 300)    # finer, faster streaks behind -> depth, heavier downpour
    far_s = iw.expr(mat, unreal.MaterialExpressionMultiply, -120, 320, const_b=0.7)
    MEL.connect_material_expressions(far, "", far_s, "A")
    streak = iw.expr(mat, unreal.MaterialExpressionAdd, 20, 100)
    MEL.connect_material_expressions(near, "", streak, "A")
    MEL.connect_material_expressions(far_s, "", streak, "B")
    rain = iw.expr(mat, unreal.MaterialExpressionCollectionParameter, -500, 500, collection=mpc, parameter_name="Rain")
    op = iw.expr(mat, unreal.MaterialExpressionMultiply, 180, 300)
    MEL.connect_material_expressions(streak, "", op, "A")
    MEL.connect_material_expressions(rain, "", op, "B")
    op2 = iw.expr(mat, unreal.MaterialExpressionMultiply, 320, 300, const_b=0.5)
    MEL.connect_material_expressions(op, "", op2, "A")
    col = iw.expr(mat, unreal.MaterialExpressionConstant3Vector, 180, -150, constant=unreal.LinearColor(0.72, 0.78, 0.86, 1))
    MEL.connect_material_property(col, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(op2, "", unreal.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat)
    return mat


def main():
    world = json.loads((iw.EXPORT / "world.json").read_text())
    with unreal.ScopedSlowTask(4, "Jinnistan: weather and time of day") as t:
        t.make_dialog(True)
        t.enter_progress_frame(1, "Weather values")
        mpc = iw.weather_collection()
        t.enter_progress_frame(1, "Window and sign materials (night lights)")
        atlas = iw.import_texture("T_FacadeAtlas.png")
        EAL.save_loaded_asset(iw.facade_material(atlas, world["facadeAtlas"]))
        EAL.save_loaded_asset(iw.signs_material())
        t.enter_progress_frame(1, "Rain")
        rain_material(mpc)
        t.enter_progress_frame(1, "Weather actor")
        cls = unreal.load_class(None, "/Script/Jinnistan.JinnistanWeather")
        if not cls:
            unreal.log_error("[jinnistan-weather] AJinnistanWeather not found: build the C++ module first, then restart the editor")
            return
        eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        have = [a for a in eas.get_all_level_actors() if a.get_class() == cls]
        w = have[0] if have else eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0))
        w.set_actor_label("Weather")
        unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("done: press Play, then T = time speed, Y = rain, E = car")


main()
