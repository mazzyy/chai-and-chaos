import bpy, bmesh, sys, mathutils
a=sys.argv[sys.argv.index("--")+1:]; tex,out=a[0],a[1]
W,D,H=float(a[2]),float(a[3]),float(a[4]); floors=float(a[5]); glass=a[6]=="glass"; ATLAS=int(a[7])
fh=H/floors; ph=fh*1.4   # plinth height (solid base, no windows)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1); ob=bpy.context.active_object
ob.scale=(W/2,D/2,H/2); ob.location=(0,0,H/2); bpy.ops.object.transform_apply(scale=True,location=True)
# atlas UVs
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004); bpy.ops.object.mode_set(mode='OBJECT')
mat=bpy.data.materials.new("bake"); mat.use_nodes=True; nt=mat.node_tree; N=nt.nodes; L=nt.links
for n in list(N):
    if n.type!='OUTPUT_MATERIAL': N.remove(n)
outn=N.get("Material Output"); emit=N.new("ShaderNodeEmission")
# facade (box proj)
tc=N.new("ShaderNodeTexCoord"); mp=N.new("ShaderNodeMapping"); sc_=(floors/4.0)/H
mp.inputs['Scale'].default_value=(sc_,sc_,sc_); L.new(tc.outputs['Object'],mp.inputs['Vector'])
fac=N.new("ShaderNodeTexImage"); img=bpy.data.images.load(tex); fac.image=img; fac.extension='REPEAT'; fac.projection='BOX'; fac.projection_blend=0.25
L.new(mp.outputs['Vector'],fac.inputs['Vector'])
concrete=N.new("ShaderNodeRGB"); concrete.outputs[0].default_value=(0.42,0.41,0.39,1)
# plinth mask: pos.z < ph
sep=N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs['Object'],sep.inputs['Vector'])
plm=N.new("ShaderNodeMath"); plm.operation='LESS_THAN'; plm.inputs[1].default_value=ph; L.new(sep.outputs['Z'],plm.inputs[0])
# roof mask: normal.z > 0.7
geo=N.new("ShaderNodeNewGeometry"); sepn=N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs['Normal'],sepn.inputs['Vector'])
rfm=N.new("ShaderNodeMath"); rfm.operation='GREATER_THAN'; rfm.inputs[1].default_value=0.7; L.new(sepn.outputs['Z'],rfm.inputs[0])
# combine: facade, then concrete where plinth, then concrete where roof
mix1=N.new("ShaderNodeMixRGB"); L.new(fac.outputs['Color'],mix1.inputs['Color1']); L.new(concrete.outputs[0],mix1.inputs['Color2']); L.new(plm.outputs['Value'],mix1.inputs['Fac'])
mix2=N.new("ShaderNodeMixRGB"); L.new(mix1.outputs['Color'],mix2.inputs['Color1']); L.new(concrete.outputs[0],mix2.inputs['Color2']); L.new(rfm.outputs['Value'],mix2.inputs['Fac'])
# x AO
ao=N.new("ShaderNodeAmbientOcclusion"); ao.samples=16; ao.inputs['Distance'].default_value=H*0.03
mul=N.new("ShaderNodeMixRGB"); mul.blend_type='MULTIPLY'; mul.inputs[0].default_value=0.9
L.new(mix2.outputs['Color'],mul.inputs['Color1']); L.new(ao.outputs['Color'],mul.inputs['Color2'])
L.new(mul.outputs['Color'],emit.inputs['Color']); L.new(emit.outputs['Emission'],outn.inputs['Surface'])
ob.data.materials.clear(); ob.data.materials.append(mat)
bimg=bpy.data.images.new("atlas",ATLAS,ATLAS); bt=N.new("ShaderNodeTexImage"); bt.image=bimg; N.active=bt
sc=bpy.context.scene; sc.render.engine='CYCLES'; sc.cycles.samples=1
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); bpy.context.view_layer.objects.active=ob
bpy.ops.object.bake(type='EMIT')
for n in list(N):
    if n.type!='OUTPUT_MATERIAL': N.remove(n)
outn=N.get("Material Output") or N.new("ShaderNodeOutputMaterial")
bsdf=N.new("ShaderNodeBsdfPrincipled"); bsdf.inputs['Roughness'].default_value=0.35 if glass else 0.8
fin=N.new("ShaderNodeTexImage"); fin.image=bimg; L.new(fin.outputs['Color'],bsdf.inputs['Base Color']); L.new(bsdf.outputs['BSDF'],outn.inputs['Surface'])
bimg.pack(); bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview upright showing base
sc.render.engine='BLENDER_EEVEE'; sc.render.resolution_x=360; sc.render.resolution_y=620
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bgn=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bgn.inputs[0]); bgn.inputs[1].default_value=0.5
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3; bpy.context.object.rotation_euler=(0.95,0.1,0.7)
cd=bpy.data.cameras.new("c"); cd.type='PERSP'; cd.lens=40
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
cam.location=mathutils.Vector((W*1.5,-max(W,D)*2.6,H*0.35)); cam.rotation_euler=(mathutils.Vector((0,0,H*0.42))-cam.location).to_track_quat('-Z','Z').to_euler()
sc.render.filepath=out.replace(".glb","_prev.png"); bpy.ops.render.render(write_still=True); print("BLD OK")
