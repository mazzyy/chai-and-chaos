import bpy, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; glb,tex,out=a[0],a[1],a[2]; ATLAS=int(a[3]); repeats=float(a[4])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active=ms[0]
if len(ms)>1: bpy.ops.object.join()
ob=bpy.context.view_layer.objects.active
mn=mathutils.Vector((1e9,)*3); mx=-mn
for c in ob.bound_box:
    w=ob.matrix_world@mathutils.Vector(c); mn=mathutils.Vector(map(min,mn,w)); mx=mathutils.Vector(map(max,mx,w))
R=max(mx-mn); scale=repeats/R
# atlas UVs (smart project) for baking
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.003); bpy.ops.object.mode_set(mode='OBJECT')
# material: tiled stone (box) x ambient occlusion -> emission (so a single EMIT bake carries colour+depth)
mat=bpy.data.materials.new("atlas"); mat.use_nodes=True; nt=mat.node_tree; nodes=nt.nodes; links=nt.links
for n in list(nodes):
    if n.type!='OUTPUT_MATERIAL': nodes.remove(n)
out_node=nodes.get("Material Output")
emit=nodes.new("ShaderNodeEmission")
mul=nodes.new("ShaderNodeMixRGB"); mul.blend_type='MULTIPLY'; mul.inputs[0].default_value=1.0
stone=nodes.new("ShaderNodeTexImage"); img=bpy.data.images.load(tex); stone.image=img; stone.extension='REPEAT'; stone.projection='BOX'; stone.projection_blend=0.3
texco=nodes.new("ShaderNodeTexCoord"); mp=nodes.new("ShaderNodeMapping"); mp.inputs['Scale'].default_value=(scale,scale,scale)
links.new(texco.outputs['Object'], mp.inputs['Vector']); links.new(mp.outputs['Vector'], stone.inputs['Vector'])
ao=nodes.new("ShaderNodeAmbientOcclusion"); ao.samples=16; ao.inputs['Distance'].default_value=R*0.06
links.new(stone.outputs['Color'], mul.inputs['Color1']); links.new(ao.outputs['Color'], mul.inputs['Color2'])
links.new(mul.outputs['Color'], emit.inputs['Color']); links.new(emit.outputs['Emission'], out_node.inputs['Surface'])
ob.data.materials.clear(); ob.data.materials.append(mat)
# bake target
bimg=bpy.data.images.new("baked_atlas", ATLAS, ATLAS); bt=nodes.new("ShaderNodeTexImage"); bt.image=bimg; nodes.active=bt
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.cycles.use_denoising=False
try: sc.cycles.device='GPU'
except: pass
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
bpy.ops.object.bake(type='EMIT')
# finalize: baked atlas -> base color, UV mapping
for n in list(nodes):
    if n.type not in ('OUTPUT_MATERIAL',): nodes.remove(n)
out_node=nodes.get("Material Output") or nodes.new("ShaderNodeOutputMaterial")
bsdf=nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs['Roughness'].default_value=0.9
fin=nodes.new("ShaderNodeTexImage"); fin.image=bimg
links.new(fin.outputs['Color'], bsdf.inputs['Base Color']); links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
bimg.pack()
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview
sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=460; sc.render.resolution_y=460
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[1].default_value=1.1
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3; bpy.context.object.rotation_euler=(0.9,0.2,0.5)
ctr=(mn+mx)/2
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.2
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
dv=mathutils.Vector((0.4,-1,0.15)).normalized(); cam.location=ctr+dv*R*2.2
cam.rotation_euler=(ctr-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True)
print("ATLAS OK")
