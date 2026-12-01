import bpy, sys, mathutils, numpy as np, os
a=sys.argv[sys.argv.index("--")+1:]; glb,out,preview=a[0],a[1],a[2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
ms=[o for o in bpy.context.scene.objects if o.type=='MESH']
ob=ms[0]
mat=ob.data.materials[0]; nt=mat.node_tree
tex=next(n for n in nt.nodes if n.type=='TEX_IMAGE'); img=tex.image
W,H=img.size; px=np.array(img.pixels[:]).reshape(H,W,4)
r,g,b=px[...,0],px[...,1],px[...,2]
L=0.299*r+0.587*g+0.114*b
cool=b-(r+g)/2          # bluish = glass
# glass where darkish AND (cool or neutral), not the bright warm walls
glass=np.clip((0.55-L)*2.0,0,1)*np.clip((cool+0.04)*6,0,1)
glass=np.clip(glass,0,1)
rough=0.85-glass*0.72   # walls 0.85, glass ~0.13
metal=glass*0.35
def mkimg(name,arr):
    im=bpy.data.images.new(name,W,H); d=np.zeros((H,W,4)); d[...,0]=arr; d[...,1]=arr; d[...,2]=arr; d[...,3]=1
    im.pixels=d.flatten().tolist(); im.pack(); return im
rimg=mkimg("rough",rough); mimg=mkimg("metal",metal)
bsdf=nt.nodes.get("Principled BSDF")
rn=nt.nodes.new("ShaderNodeTexImage"); rn.image=rimg; rn.image.colorspace_settings.name='Non-Color'
mn=nt.nodes.new("ShaderNodeTexImage"); mn.image=mimg; mn.image.colorspace_settings.name='Non-Color'
# share the base UV
uvn=nt.nodes.new("ShaderNodeUVMap")
for n in (rn,mn): nt.links.new(uvn.outputs['UV'], n.inputs['Vector'])
nt.links.new(tex.inputs.get('Vector') or uvn.outputs['UV'], uvn.outputs['UV']) if False else None
nt.links.new(rn.outputs['Color'], bsdf.inputs['Roughness'])
nt.links.new(mn.outputs['Color'], bsdf.inputs['Metallic'])
bpy.ops.file.pack_all()
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
# preview with a sky so glass reflects
sc=bpy.context.scene; sc.render.engine='BLENDER_EEVEE'
try: sc.eevee.use_raytracing=True
except: pass
sc.render.resolution_x=460; sc.render.resolution_y=460; sc.render.film_transparent=False
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; sky=wd.node_tree.nodes.new("ShaderNodeTexSky"); wd.node_tree.links.new(sky.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=1.0
mn_=mathutils.Vector((1e9,)*3); mx=-mn_
for c in ob.bound_box:
    w=ob.matrix_world@mathutils.Vector(c); mn_=mathutils.Vector(map(min,mn_,w)); mx=mathutils.Vector(map(max,mx,w))
ctr=(mn_+mx)/2; R=max(mx-mn_)
bpy.ops.object.light_add(type='SUN'); bpy.context.object.data.energy=3
cd=bpy.data.cameras.new("c"); cd.type='ORTHO'; cd.ortho_scale=R*1.15
cam=bpy.data.objects.new("c",cd); sc.collection.objects.link(cam); sc.camera=cam
dv=mathutils.Vector((0.6,0.9,0.15)).normalized(); cam.location=ctr+dv*R*2.2
cam.rotation_euler=(ctr-cam.location).normalized().to_track_quat('-Z','Z').to_euler()
sc.render.filepath=preview; bpy.ops.render.render(write_still=True)
print("GLASS OK")
