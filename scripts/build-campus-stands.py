"""Measure the actual GLB ground and build fixed, labelled ground landing stands."""
import bpy,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path.cwd();asset=root/'web/assets/campus'
data=json.loads((asset/'airspace.json').read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
for name in ['utc-campus.glb','extension.glb']:
    bpy.ops.import_scene.gltf(filepath=str(asset/name))
vs=[];fs=[]
for o in bpy.context.scene.objects:
    if o.type!='MESH':continue
    mesh=o.data;mesh.calc_loop_triangles();offset=len(vs)
    vs.extend(o.matrix_world@v.co for v in mesh.vertices)
    fs.extend(tuple(offset+i for i in t.vertices) for t in mesh.loop_triangles)
tree=BVHTree.FromPolygons(vs,fs,all_triangles=True)
for p in data['pads']:
    x,y,_=p['position'];heights=[]
    for dx in [-4,0,4]:
        for dy in [-4,0,4]:
            hit=tree.ray_cast(Vector((x+dx,y+dy,150)),Vector((0,0,-1)),200)[0]
            if hit is None or hit.z>5:raise RuntimeError('Not ground: '+p['id'])
            heights.append(hit.z)
    p['ground_z']=max(heights);p['surface_z']=max(heights)+.12
    p['position'][2]=p['surface_z']+p['uav_center_offset_m']
    p['ground_min_z']=min(heights)
bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);return m
green=mat('Stand',(.04,.33,.25));white=mat('Marking',(.96,.96,.84));gold=mat('Center',(.95,.65,.16))
def box(pos,size,material):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos);o=bpy.context.object;o.scale=size;o.data.materials.append(material)
for p in data['pads']:
    x,y,_=p['position'];z=p['surface_z'];base=p['ground_min_z']-.03
    box((x,y,(base+z)/2),(8,8,z-base),green)
    for dx in [-3.7,3.7]:box((x+dx,y,z+.01),(.12,7.5,.02),white)
    for dy in [-3.7,3.7]:box((x,y+dy,z+.01),(7.5,.12,.02),white)
    for dx in [-1.2,1.2]:box((x+dx,y,z+.015),(.35,3.3,.03),white)
    box((x,y,z+.015),(2.4,.35,.03),white)
    bpy.ops.object.text_add(location=(x,y-3.15,z+.02))
    o=bpy.context.object;o.data.body=p['code'];o.data.align_x='CENTER';o.data.size=.55;o.data.materials.append(gold)
    bpy.ops.object.convert(target='MESH')
bpy.ops.export_scene.gltf(filepath=str(asset/'stands.glb'),export_format='GLB')
(asset/'airspace.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('GROUND_STANDS',len(data['pads']))
