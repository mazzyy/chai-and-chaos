import json, sys, math
from collections import defaultdict
src, dst = sys.argv[1], sys.argv[2]
w = json.load(open(src))
ch = w['chunks']
# district centers from chunk clusters (nearest-center grouping around seed centers)
seeds = {'airport':(9600,-6600),'seaview':(-1200,6200),'clifton':(-3400,3200),'saddar':(-4000,-1200),'mazar':(-2400,-3400)}
grp = defaultdict(list)
for c in ch:
    e,s=c['east'],c['south']
    d=min(seeds, key=lambda k:(e-seeds[k][0])**2+(s-seeds[k][1])**2); grp[d].append((e,s))
box={}
for d,pts in grp.items():
    es=[p[0] for p in pts]; ss=[p[1] for p in pts]
    box[d]=[min(es)-200,min(ss)-200,max(es)+200,max(ss)+200]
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
print("deltas:", {d:(round(delta[d][0]),round(delta[d][1])) for d in delta})
def dist_of(e,s): return min(seeds, key=lambda k:(e-cen(box[k])[0])**2+(s-cen(box[k])[1])**2)
def off(e,s): d=dist_of(e,s); return e+delta[d][0], s+delta[d][1]
# apply to all positioned elements
for key in ('chunks','tiles','signs','setpieces'):
    for it in w.get(key,[]):
        if 'east' in it and 'south' in it:
            it['east'],it['south']=[round(v,2) for v in off(it['east'],it['south'])]
# both the scattered instances (trees/palms/tanks/lights) AND the facade/street props
# (balconies, AC units, doors, gates, dish-antennas, carts, tomb-panels...) are absolute
# [east, south, ...] lists and MUST ride the same per-district delta as their buildings,
# or walls slide away from their own balconies/doors. Earlier this missed w['props'].
for group in ('instances', 'props'):
    for arr in w.get(group, {}).values():
        for t in arr:
            if isinstance(t, list) and len(t) >= 2:
                ne, ns = off(t[0], t[1]); t[0], t[1] = round(ne, 2), round(ns, 2)
# update region centers in manifest (for saddar player-start etc.)
for r in w.get('regions',[]):
    if 'center' in r and len(r['center'])==2:
        ne,ns=off(r['center'][0],r['center'][1]); r['center']=[round(ne,1),round(ns,1)]
# report envelope
es=[c['east'] for c in w['chunks']]; ss=[c['south'] for c in w['chunks']]
print(f"new chunk envelope {(max(es)-min(es))/1000:.1f} x {(max(ss)-min(ss))/1000:.1f} km")
json.dump(w, open(dst,'w'))
# also dump deltas for the hero/mazar re-anchor
json.dump({'seeds':{k:cen(box[k]) for k in box},'delta':delta}, open(dst+'.deltas.json','w'))
print("wrote", dst)
