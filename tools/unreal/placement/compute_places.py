import json
from collections import defaultdict
# replicate compact_world.py off() exactly, from the ORIGINAL world
w = json.load(open("/Users/soomro/Desktop/Projects/GTA Pakistan/build/unreal/world.orig.json"))
ch = w['chunks']
seeds = {'airport':(9600,-6600),'seaview':(-1200,6200),'clifton':(-3400,3200),'saddar':(-4000,-1200),'mazar':(-2400,-3400)}
grp = defaultdict(list)
for c in ch:
    e,s=c['east'],c['south']
    d=min(seeds, key=lambda k:(e-seeds[k][0])**2+(s-seeds[k][1])**2); grp[d].append((e,s))
box={}
for d,pts in grp.items():
    es=[p[0] for p in pts]; ss=[p[1] for p in pts]; box[d]=[min(es)-200,min(ss)-200,max(es)+200,max(ss)+200]
cen=lambda b:((b[0]+b[2])/2,(b[1]+b[3])/2); half=lambda b:((b[2]-b[0])/2,(b[3]-b[1])/2)
gc=(sum(cen(b)[0] for b in box.values())/len(box), sum(cen(b)[1] for b in box.values())/len(box))
Sc=0.55; MARG=300
nc={d:(gc[0]+(cen(box[d])[0]-gc[0])*Sc, gc[1]+(cen(box[d])[1]-gc[1])*Sc) for d in box}
ds=list(box)
for _ in range(500):
    for i in range(len(ds)):
        for j in range(i+1,len(ds)):
            a,b=ds[i],ds[j]; ha=half(box[a]); hb=half(box[b])
            dx=nc[b][0]-nc[a][0]; dy=nc[b][1]-nc[a][1]
            ox=(ha[0]+hb[0]+MARG)-abs(dx); oy=(ha[1]+hb[1]+MARG)-abs(dy)
            if ox>0 and oy>0:
                if ox<oy:
                    sh=ox/2*(1 if dx>=0 else -1); nc[a]=(nc[a][0]-sh,nc[a][1]); nc[b]=(nc[b][0]+sh,nc[b][1])
                else:
                    sh=oy/2*(1 if dy>=0 else -1); nc[a]=(nc[a][0],nc[a][1]-sh); nc[b]=(nc[b][0],nc[b][1]+sh)
delta={d:(nc[d][0]-cen(box[d])[0], nc[d][1]-cen(box[d])[1]) for d in box}
def dist_of(e,s): return min(seeds, key=lambda k:(e-cen(box[k])[0])**2+(s-cen(box[k])[1])**2)
def off(e,s): d=dist_of(e,s); return e+delta[d][0], s+delta[d][1]
places=[("Saddar",-3734.40,-1093.30),("Empress Market",-3106.66,-1693.06),("Burns Road",-4610.42,-1306.97),
        ("Mazar-e-Quaid",-2128.61,-3068.60),("Jamshed Quarters",-2086.30,-3175.30),("Clifton",-3194.20,3514.30),
        ("Sea View",-958.20,6317.10),("Airport",9835.40,-6278.50)]
for nm,e,s in places:
    ne,ns=off(e,s)
    print(f'\t\t{{ TEXT("{nm}"), FVector2D({ne*100:.0f}.f, {ns*100:.0f}.f) }},')
