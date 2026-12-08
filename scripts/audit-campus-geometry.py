"""Independent ray audit against triangles imported from the actual shipped GLBs.

Run check-campus-network.mjs --export first. Samples centre and 26 parallel
offset rays at 3 m (corridor envelope); conservative solid boxes remain the
planner's primary volume constraint. No claim of continuous swept-mesh proof.
"""
import bpy, json, itertools
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
root=Path.cwd()
bpy.ops.wm.read_factory_settings(use_empty=True)
for name in ['utc-campus.glb','extension.glb','stands.glb']:
    bpy.ops.import_scene.gltf(filepath=str(root/'web/assets/campus'/name))
vertices=[];faces=[]
deps=bpy.context.evaluated_depsgraph_get()
for obj in bpy.context.scene.objects:
    if obj.type!='MESH':continue
    evaluated=obj.evaluated_get(deps);mesh=evaluated.to_mesh();mesh.calc_loop_triangles()
    offset=len(vertices)
    vertices.extend([evaluated.matrix_world@v.co for v in mesh.vertices])
    faces.extend([tuple(offset+i for i in t.vertices) for t in mesh.loop_triangles])
    evaluated.to_mesh_clear()
tree=BVHTree.FromPolygons(vertices,faces,all_triangles=True)
data=json.loads((root/'runs/campus-network-audit.json').read_text(encoding='utf-8'))
hits=[];rays=0
for edge in data['edges']:
    a=Vector(edge['a']);b=Vector(edge['b']);delta=b-a
    if delta.length<1e-8:continue
    offsets = itertools.product([-3,0,3],[-3,0,3],[0]) if edge.get("kind")=="approach" else itertools.product([-3,0,3],repeat=3)
    for xyz in offsets:
        hit=tree.ray_cast(a+Vector(xyz),delta.normalized(),delta.length)
        rays+=1
        if hit[0] is not None:hits.append(dict(edge=edge['id'],offset=xyz,position=list(hit[0])))
report=dict(glbs=['utc-campus.glb','extension.glb','stands.glb'],triangles=len(faces),edges=len(data['edges']),rays=rays,hits=hits)
(root/'runs/campus-geometry-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('GEOMETRY_AUDIT',json.dumps({k:v if k!='hits' else len(v) for k,v in report.items()}))
if hits:raise RuntimeError(f'{len(hits)} triangle intersections; see runs/campus-geometry-audit.json')
