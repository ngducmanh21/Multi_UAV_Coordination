import bpy,json,re
from mathutils import Vector
from pathlib import Path
root=Path.cwd()
bpy.ops.wm.open_mainfile(filepath=str(root/'runs/utc-campus-ready.blend'))
meta=json.loads((root/'web/assets/campus/metadata.json').read_text(encoding='utf-8'))
names={p['id']:p['name'] for p in meta['landmarks']}
groups={};boxes=[]
for o in bpy.context.scene.objects:
 if o.type!='MESH' or o.hide_render:continue
 pts=[o.matrix_world@Vector(p) for p in o.bound_box]
 a=[min(p[i] for p in pts) for i in range(3)];b=[max(p[i] for p in pts) for i in range(3)]
 m=re.search(r'_L_(.*?)\.blend',o.name);key=m[1] if m else None
 if key in names:groups.setdefault(key,[]).append((a,b))
 # Keep thin roofs, signs and large elevated meshes; only ground-level geometry is excluded.
 if b[2]>2:
  boxes.append({'id':'source-'+str(len(boxes)+1),'name':o.name,'min':a,'max':b,'group':key})
buildings=[]
for key,parts in groups.items():
 a=[min(p[0][i] for p in parts) for i in range(3)];b=[max(p[1][i] for p in parts) for i in range(3)]
 buildings.append({'id':key,'name':names[key],'min':a,'max':b,'height':b[2]-a[2]})
out={'coordinate_system':'source-local Z-up; 1 source unit treated as 1 simulation metre, unverified','source_glb_sha256':meta['glb_sha256'],'buildings':buildings,'obstacles':boxes}
(root/'web/assets/campus/collision-source.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(buildings,ensure_ascii=True));print('OBSTACLES',len(boxes))
