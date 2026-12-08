"""Build a separate simulation extension GLB; source campus is never overwritten."""
import bpy,json,math
from pathlib import Path
root=Path.cwd();data=json.loads((root/'web/assets/campus/airspace.json').read_text(encoding='utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
colors={'ground':(0.31,0.43,0.34,1),'paving':(.60,.65,.61,1),'road':(.19,.25,.28,1),'marking':(.85,.85,.65,1),'wall':(.79,.83,.80,1),'roof':(.36,.46,.49,1),'glass':(.17,.37,.46,1),'accent':(.10,.55,.51,1),'medical':(.86,.38,.30,1),'tree':(.19,.37,.25,1),'trunk':(.35,.29,.20,1),'metal':(.55,.64,.69,1),'solar':(.09,.24,.36,1)}
parts={k:([],[]) for k in colors}
def box(x,y,z,w,d,h,mat):
 vs,fs=parts[mat];n=len(vs)
 vs.extend([(x+sx*w/2,y+sy*d/2,z+sz*h/2) for sx,sy,sz in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]])
 fs.extend([tuple(n+i for i in f) for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]])
def crown(x,y,z,r,h):
 vs,fs=parts['tree'];n=len(vs);vs.extend([(x,y,z+h),(x-r,y,z),(x,y-r,z),(x+r,y,z),(x,y+r,z),(x,y,z-h*.5)])
 fs.extend([tuple(n+i for i in f) for f in [(0,1,2),(0,2,3),(0,3,4),(0,4,1),(5,2,1),(5,3,2),(5,4,3),(5,1,4)]])
box(0,0,-2,600,530,3,'ground')
for x in [-280,-225,-120,120,225,280]:
 box(x,0,-.3,10,510,.5,'road')
 for y in range(-250,251,18):box(x,y,.02,.5,7,.08,'marking')
for y in [-245,-165,165,245]:
 box(0,y,-.2,575,10,.5,'road')
 for x in range(-280,281,18):box(x,y,.1,7,.5,.08,'marking')
for b in data['buildings']:
 if b['provenance']!='simulation-extension':continue
 a,c=b['min'],b['max'];x=(a[0]+c[0])/2;y=(a[1]+c[1])/2;w=c[0]-a[0];d=c[1]-a[1];h=c[2]
 box(x,y,.1,w+8,d+8,.3,'paving');box(x,y,h/2,w,d,h,'wall');box(x,y,h+.3,w+1,d+1,.6,'roof')
 for z in range(3,int(h)-1,4):
  for xx in range(int(a[0])+3,int(c[0])-2,5):
   for yy in [a[1]-.06,c[1]+.06]:box(xx,yy,z,3.2,.15,2.1,'glass')
  for yy in range(int(a[1])+3,int(c[1])-2,5):
   for xx in [a[0]-.06,c[0]+.06]:box(xx,yy,z,.15,3.2,2.1,'glass')
  box(x,y,z+1.6,w+.4,d+.4,.25,'roof')
 box(x,a[1]-1,2.2,7,2,4.4,'glass');box(x,a[1]-2,4.6,10,5,.5,'accent')
 for i in range(3):box(a[0]+5+i*6,c[1]-5,h+1.2,4,5,1.5,'solar')
 box(c[0]-6,a[1]+6,h+1,5,4,1.5,'metal')
 if b['id']=='medical':
  box(x,c[1]+.2,h*.65,2,.4,7,'medical');box(x,c[1]+.25,h*.65,7,.4,2,'medical')
 if b['id']=='hub':box(x,y,h+.7,12,12,.6,'accent')
for o in data['obstacles']:
 a,b=o['min'],o['max'];x=(a[0]+b[0])/2;y=(a[1]+b[1])/2;h=b[2];r=(b[0]-a[0])/2
 if o['kind']=='tree':
  box(x,y,h*.3,.8,.8,h*.6,'trunk');crown(x,y,h*.65,r,h*.35);crown(x,y,h*.5,r*.9,h*.2)
 elif o['kind']=='mast':
  box(x,y,h/2,1.5,1.5,h,'metal')
  for z in range(8,h,8):box(x,y,z,8,1,.6,'medical')
 elif o['kind']=='crane':
  box(x,y,h/2,2,2,h,'marking');box(x,y,h-2,10,2,2,'marking');box(x+4,y,h*.75,.2,.2,h*.4,'metal')
 else:box(x,y,h/2,10,10,h,'metal')
for name,(vs,fs) in parts.items():
 mesh=bpy.data.meshes.new(name);mesh.from_pydata(vs,[],fs);mesh.update();obj=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(obj)
 mat=bpy.data.materials.new(name);mat.diffuse_color=colors[name];mat.use_nodes=True;bsdf=mat.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Base Color'].default_value=colors[name];bsdf.inputs['Roughness'].default_value=.65;mesh.materials.append(mat)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'runs/utc-campus-extension.blend'))
bpy.ops.export_scene.gltf(filepath=str(root/'web/assets/campus/extension.glb'),export_format='GLB',export_animations=False,export_cameras=False,export_lights=False)
print('EXTENSION_READY')
