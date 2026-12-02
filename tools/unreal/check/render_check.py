"""Read-only: load L_KarachiCity, load the streamed cells around each place, wait for shaders, capture PNGs, quit. Saves nothing."""
import math, os, time, unreal
OUT = os.path.dirname(os.path.abspath(__file__)) + "/renders" if "__file__" in globals() else os.environ["JR_OUT"]
OUT = os.environ.get("JR_OUT", OUT); os.makedirs(OUT, exist_ok=True)
def log(m): unreal.log(f"[jr] {m}")
# east=+X south=+Y, 100 cm per metre (calibrated in JinnistanPlayerController.cpp)
SHOTS = [  # name, target(e,s,up) m, camera offset (e,s,up) m
 ("mazar", (-1000.6,-4601.6,18), (150,170,60), 900),
 ("mazar_ground", (-1000.6,-4601.6,14), (120,20,3), 900),
 ("empress", (-1438.7,-2096.1,12), (90,110,45), 700),
 ("burns_road", (-2160,-2005,8), (60,60,30), 600),
 ("clifton_aerial", (-1916,2271,0), (350,450,260), 1000),
 ("seaview", (-580,6574,0), (-300,-350,160), 1000),
]
les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
les.load_level("/Game/Jinnistan/Maps/L_KarachiCity")
W = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
WPL = unreal.WorldPartitionBlueprintLibrary
eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
guids=set()
for n,t,o,r in SHOTS:
    b = unreal.Box(unreal.Vector((t[0]-r)*100,(t[1]-r)*100,-500000), unreal.Vector((t[0]+r)*100,(t[1]+r)*100,500000))
    try:
        res = WPL.get_intersecting_actor_descs(b); res = res[1] if isinstance(res,tuple) else res
        g=[d.get_editor_property("guid") for d in res]; WPL.load_actors(g); log(f"{n}: loaded {len(g)} actors")
    except Exception as e: log(f"{n}: load failed {e}")
rt = unreal.RenderingLibrary.create_render_target2d(W,1600,900,unreal.TextureRenderTargetFormat.RTF_RGBA8)
cap = eas.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0,0,0))
c = cap.get_component_by_class(unreal.SceneCaptureComponent2D)
for k,v in (("texture_target",rt),("capture_source",unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR),("capture_every_frame",True),("always_persist_rendering_state",True),("fov_angle",65.0)):
    try: c.set_editor_property(k,v)
    except Exception as e: log(f"{k}: {e}")
S={"i":0,"f":0,"t0":time.time()}; log(f"start")
def aim(i):
    n,t,o,r=SHOTS[i]
    p=unreal.Vector((t[0]+o[0])*100,(t[1]+o[1])*100,(t[2]+o[2])*100)
    q=unreal.Vector(t[0]*100,t[1]*100,t[2]*100)
    cap.set_actor_location_and_rotation(p, unreal.MathLibrary.find_look_at_rotation(p,q), False, False)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(p, unreal.MathLibrary.find_look_at_rotation(p,q))
aim(0)
def tick(dt):
    try:
        S["f"]+=1
        warm = 420 if S["i"]==0 else 150
        if S["f"]<warm: return
        if time.time()-S["t0"] < (240 if S["i"]==0 else 20): return
        n=SHOTS[S["i"]][0]
        c.capture_scene()
        unreal.RenderingLibrary.export_render_target(W,rt,OUT,n+".png"); log(f"wrote {n} frames={S['f']} dt={dt:.3f}")
        S["i"]+=1; S["f"]=0; S["t0"]=time.time()
        if S["i"]>=len(SHOTS):
            unreal.unregister_slate_post_tick_callback(h); log("DONE"); unreal.SystemLibrary.execute_console_command(W,"QUIT_EDITOR")
        else: aim(S["i"])
    except Exception as e:
        log(f"tick error {e}"); unreal.unregister_slate_post_tick_callback(h); unreal.SystemLibrary.execute_console_command(W,"QUIT_EDITOR")
h=unreal.register_slate_post_tick_callback(tick)
log("ready")
