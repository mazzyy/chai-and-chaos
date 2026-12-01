import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; glb,out=a[0],a[1]; ATLAS=int(a[2]); target_h=float(a[3]); marble_tex=a[4]; tile_m=float(a[5])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active=ms[0]
if len(ms)>1: bpy.ops.object.join()
ob=bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

def bounds(o):
    mn=mathutils.Vector((1e9,)*3); mx=-mn
    for c in o.bound_box:
        w=o.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
    return mn,mx
mn,mx=bounds(ob); size=mx-mn; ctr=(mn+mx)/2
bw=max(size.x,size.y)

def addbox(w,d,h,loc):
    bpy.ops.mesh.primitive_cube_add(size=1); o=bpy.context.active_object
    o.scale=(w,d,h); o.location=loc; bpy.ops.object.transform_apply(scale=True,location=True)
    return o
# two marble steps the mausoleum stands on (the Mazar's raised terrace)
p1=addbox(bw*1.30, bw*1.30, size.z*0.05, (ctr.x, ctr.y, mn.z - size.z*0.025))
p2=addbox(bw*1.55, bw*1.55, size.z*0.05, (ctr.x, ctr.y, mn.z - size.z*0.075))
bpy.ops.object.select_all(action='DESELECT')
for o in (ob,p1,p2): o.select_set(True)
bpy.context.view_layer.objects.active=ob; bpy.ops.object.join()
ob=bpy.context.view_layer.objects.active

# re-centre on origin, base at z=0, then scale to real height
mn,mx=bounds(ob); ctr=(mn+mx)/2
ob.location=(-ctr.x,-ctr.y,-mn.z); bpy.ops.object.transform_apply(location=True)
mn,mx=bounds(ob); s=target_h/(mx.z-mn.z); ob.scale=(s,s,s); bpy.ops.object.transform_apply(scale=True)
mn,mx=bounds(ob); R=max(mx-mn)

# atlas UVs
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003); bpy.ops.object.mode_set(mode='OBJECT')
# white-marble (off-white + faint grey veining) x ambient occlusion -> emission, single EMIT bake
mat=bpy.data.materials.new("marble"); mat.use_nodes=True; nt=mat.node_tree; nodes=nt.nodes; links=nt.links
for n in list(nodes):
    if n.type!='OUTPUT_MATERIAL': nodes.remove(n)
out_node=nodes.get("Material Output")
emit=nodes.new("ShaderNodeEmission")
mul=nodes.new("ShaderNodeMixRGB"); mul.blend_type='MULTIPLY'; mul.inputs[0].default_value=0.4  # AO at 40% so flats stay bright
# marble base: the user's reference marble texture, box-projected (triplanar) over the whole model
marble=nodes.new("ShaderNodeTexImage"); marble.image=bpy.data.images.load(marble_tex)
marble.extension='REPEAT'; marble.projection='BOX'; marble.projection_blend=0.35
texco=nodes.new("ShaderNodeTexCoord"); mp=nodes.new("ShaderNodeMapping")
sgen=1.0/tile_m; mp.inputs['Scale'].default_value=(sgen,sgen,sgen)
links.new(texco.outputs['Object'], mp.inputs['Vector']); links.new(mp.outputs['Vector'], marble.inputs['Vector'])
ao=nodes.new("ShaderNodeAmbientOcclusion"); ao.samples=16; ao.inputs['Distance'].default_value=R*0.03
links.new(marble.outputs['Color'], mul.inputs['Color1']); links.new(ao.outputs['Color'], mul.inputs['Color2'])
links.new(mul.outputs['Color'], emit.inputs['Color']); links.new(emit.outputs['Emission'], out_node.inputs['Surface'])
ob.data.materials.clear(); ob.data.materials.append(mat)
bimg=bpy.data.images.new("marble_atlas", ATLAS, ATLAS); bt=nodes.new("ShaderNodeTexImage"); bt.image=bimg; nodes.active=bt
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.cycles.use_denoising=False
try: sc.cycles.device='GPU'
except: pass
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
bpy.ops.object.bake(type='EMIT')
# finalize: baked atlas -> polished marble Principled
for n in list(nodes):
    if n.type!='OUTPUT_MATERIAL': nodes.remove(n)
out_node=nodes.get("Material Output") or nodes.new("ShaderNodeOutputMaterial")
bsdf=nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs['Roughness'].default_value=0.35
fin=nodes.new("ShaderNodeTexImage"); fin.image=bimg
links.new(fin.outputs['Color'], bsdf.inputs['Base Color']); links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
bimg.pack()
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview (3/4)
sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=480; sc.render.resolution_y=520
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[1].default_value=1.0
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3.0; bpy.context.object.rotation_euler=(0.95,0.15,0.5)
ctr=(mn+mx)/2
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=50
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
dv=mathutils.Vector((0.7,-1.0,0.45)).normalized(); cam.location=ctr+dv*R*1.9
cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True)
print("MAZAR OK  Rscale=%.3f"%s)
