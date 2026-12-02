"""Blender-only showcase of the billboard and traffic-signal kits (not a game area): one row of every type along a road."""
import json, sys, random
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / "unreal"), str(ROOT / "tools" / "hero")]
from export_for_unreal import GLBWriter
import kit as K, billboard_kit as BB, traffic_kit as TK, villa_kit as VK
from kit import lin
OUT = ROOT / "build/hero/showcase"; OUT.mkdir(parents=True, exist_ok=True)
for f in OUT.glob("*.glb"): f.unlink()
m, g = K.Mesh(), K.Mesh()
rng = random.Random(3)
pf = VK.PF((-20, -60), (1, 0), (0, 1), 0)
pf.flat(g, "road", -20, 260, 0, 12, .04, lin(118, 116, 112), .55)                 # road along x, z 0..12
pf.flat(g, "slabs", -20, 260, -14, 0, .2, lin(200, 196, 188), .6)                 # footpath north
pf.flat(g, "slabs", -20, 260, 12, 26, .2, lin(200, 196, 188), .6)                 # footpath south
pf.flat(g, "verge", -20, 260, -60, -14, .1, lin(236, 226, 210), .5)
pf.flat(g, "verge", -20, 260, 26, 60, .1, lin(236, 226, 210), .5)
pf.flat(g, "road", 110, 122, -60, 60, .045, lin(118, 116, 112), .55)               # a crossing road for the junction
Z = lambda z: z - 60                                                               # pf origin z offset
BB.unipole(m, (10, Z(-8)), (1, 0), k_front=7, k_back=1)                            # flat unipole
BB.unipole(m, (40, Z(-8)), (1, 0), k_front=8, k_back=3, vee=40)                    # V unipole
blk = VK.PF((60, Z(-40)), (1, 0), (0, 1), 0); blk.box(m, "cwhite", 0, 18, 0, 12, 0, 16, lin(244, 240, 230), .6)   # a block for roof + wrap
BB.rooftop(m, (69, Z(-34)), (0, 1), 16, W=12, k=10)
BB.wrap(m, (62, Z(-28)), (76, Z(-28)), (0, 1), 3.5, 13.5, 9)
BB.led(m, (95, Z(-6)), (0, 1), k=11)
BB.gantry(m, (140, Z(-1.5)), (140, Z(13.5)), k_front=2, k_back=0)
for x in (170, 185):                                                               # lamp-post banners on two street lights
    B = np.array([x, 0.2, Z(-1)])
    K.tube(m, "metal", B, B + np.array([0, 9, 0]), .1, .07, lin(150, 152, 150), .5, 0, 8)
    BB.pole_banners(m, (x, Z(-1)), (1, 0), k=3)
J = np.array([116.0, Z(6)])                                                        # junction of the two roads
TK.junction(m, J, [((1, 0), 6.0), ((-1, 0), 6.0), ((0, 1), 6.0), ((0, -1), 6.0)], rng)
TK.blinker(m, (210, Z(-1)), (-1, 0))
TK.pole(m, (225, Z(-1)), (-1, 0), state="green")
TK.ped(m, (232, Z(-1)), (0, 1), walk=True)
for name, mm in (("SC_Things", m), ("SC_Ground", g)):
    w = GLBWriter(); w.mesh(name, mm.prims()); w.write(OUT / f"{name}.glb")
line = [[float(x), float(Z(6))] for x in np.linspace(-20, 260, 30)]
cams = [dict(name="unipole", pos=[-12, Z(14), 2], target=[10, Z(-8), 12], lens=22), dict(name="vee", pos=[28, Z(18), 2], target=[40, Z(-8), 11], lens=24),
        dict(name="roof_wrap", pos=[66, Z(16), 2], target=[69, Z(-30), 12], lens=20), dict(name="led", pos=[88, Z(16), 1.8], target=[95, Z(-6), 8], lens=24),
        dict(name="junction", pos=[92, Z(20), 2], target=[116, Z(6), 4], lens=22), dict(name="gantry", pos=[160, Z(6), 1.8], target=[140, Z(6), 7], lens=24),
        dict(name="banners", pos=[196, Z(12), 1.8], target=[178, Z(-1), 6], lens=24), dict(name="signals", pos=[218, Z(10), 1.7], target=[222, Z(-2), 3], lens=26),
        dict(name="aerial", pos=[120, Z(70), 55], target=[120, Z(0), 0], lens=24)]
(OUT / "layout.json").write_text(json.dumps(dict(origin=[0, 0], line=line, cams=cams)))
print("showcase", m.ntris(), "triangles")
