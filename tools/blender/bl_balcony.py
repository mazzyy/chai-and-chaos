import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,out=a[0],a[1]
W,D,H=float(a[2]),float(a[3]),float(a[4]); floors=int(a[5]); cols=int(a[6]); glass=a[7]=="glass"
# sill_lo / sill_hi = window-sill height as a fraction of the wall (0=ground, 1=top), measured
# straight off the facade image; balconies sit on these real sills, evenly spaced per floor.
sill_lo=float(a[8]); sill_hi=float(a[9]); railstyle=a[10]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1); ob=bpy.context.active_object
ob.scale=(W,D,H); ob.location=(0,0,H/2); bpy.ops.object.transform_apply(scale=True,location=True)
def imat(n,p,r,m):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; nt=mat.node_tree; b=nt.nodes.get("Principled BSDF")
    ti=nt.nodes.new("ShaderNodeTexImage"); ti.image=bpy.data.images.load(p); ti.extension='EXTEND'
    nt.links.new(ti.outputs["Color"],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
def cmat(n,c,r,m=0.0):
    mat=bpy.data.materials.new(n); mat.use_nodes=True; b=mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value=(*c,1); b.inputs["Roughness"].default_value=r; b.inputs["Metallic"].default_value=m; return mat
facade=imat("facade",tex,0.3 if glass else 0.85,0.1 if glass else 0.0); roof=cmat("roof",(0.22,0.22,0.23),0.95)
ob.data.materials.append(facade); ob.data.materials.append(roof)
# facade UV (full height once) + roof mat
me=ob.data; zs=[v.co.z for v in me.vertices]; z0,z1=min(zs),max(zs)
xs=[v.co.x for v in me.vertices]; ys=[v.co.y for v in me.vertices]; x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
bpy.ops.object.mode_set(mode='EDIT'); bm=bmesh.from_edit_mesh(me); uv=bm.loops.layers.uv.verify()
for f in bm.faces:
    if abs(f.normal.z)>0.7:
        f.material_index=1
        for l in f.loops: l[uv].uv=(0,0)
        continue
    f.material_index=0; useX=abs(f.normal.y)>abs(f.normal.x)
    for l in f.loops:
        v=l.vert.co; u=((v.x-x0)/(x1-x0) if useX else (v.y-y0)/(y1-y0))
        l[uv].uv=(u,(v.z-z0)/(z1-z0))
bmesh.update_edit_mesh(me); bpy.ops.object.mode_set(mode='OBJECT')
# balcony geometry on the front (-Y)
slabm=cmat("slab",(0.80,0.78,0.74),0.8); railm=cmat("rail",(0.62,0.70,0.75),0.12,0.1) if railstyle=="glass" else cmat("rail",(0.09,0.09,0.10),0.4,0.5)
depth=2.1; rail_h=1.1; slab_t=0.32; inset=0.35
yf=y0  # front plane (-Y)
def addbox(w,d,h,loc,mat):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.active_object
    o.scale=(w/2,d/2,h/2); o.location=loc; bpy.ops.object.transform_apply(scale=True,location=True)
    o.data.materials.append(mat); return o
parts=[ob]
bw=(W/cols)*0.74                                     # one balcony per window, centred in each bay
sills=[sill_lo+(sill_hi-sill_lo)*(k/(floors-1) if floors>1 else 0) for k in range(floors)]
for fl in range(floors):
    sill_z=z0+sills[fl]*(z1-z0)                     # the real window-sill height off the image
    z=sill_z-slab_t/2                              # slab top sits exactly at the sill (step-out level)
    rz=z+slab_t/2+rail_h/2                          # railing rises above the sill, across the window bottom
    for c in range(cols):
        cx=x0+(c+0.5)*W/cols
        parts.append(addbox(bw,depth,slab_t,(cx,yf-depth/2,z),slabm))                 # slab
        parts.append(addbox(bw,depth,0.07,(cx,yf-depth/2,z+slab_t/2+rail_h),railm))   # top hand-rail cap
        parts.append(addbox(0.09,depth,rail_h,(cx-bw/2,yf-depth/2,rz),railm))         # side returns
        parts.append(addbox(0.09,depth,rail_h,(cx+bw/2,yf-depth/2,rz),railm))
        if railstyle=="glass":
            parts.append(addbox(bw,0.05,rail_h,(cx,yf-depth+0.03,rz),railm))          # glass panel
        else:
            parts.append(addbox(bw,0.05,0.1,(cx,yf-depth+0.04,z+slab_t/2+0.09),railm))# bottom rail
            nb=max(2,int(bw/0.42))                                                    # wrought-iron balusters
            for i in range(nb+1):
                bx=cx-bw/2+i*(bw/nb)
                parts.append(addbox(0.045,0.045,rail_h,(bx,yf-depth+0.04,rz),railm))
bpy.ops.object.select_all(action='DESELECT')
for p in parts: p.select_set(True)
bpy.context.view_layer.objects.active=ob; bpy.ops.object.join()
bpy.ops.file.pack_all(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# front render
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=360; sc.render.resolution_y=680
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[1].default_value=1.0
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=2.8; bpy.context.object.rotation_euler=(1.0,0.2,0.5)
ctr=mathutils.Vector((0,0,H/2))
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=48
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*0.13,-max(W,D)*3.0,H*0.5)); cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True); print("BALC OK")
