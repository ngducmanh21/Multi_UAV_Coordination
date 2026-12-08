import json,random
from pathlib import Path
root=Path(__file__).resolve().parents[1];out=root/'web/assets/campus'
source=json.loads((out/'collision-source.json').read_text(encoding='utf-8'))
specs=[('hub','Trung tâm điều phối',-165,0,36,30,16,'hub'),('medical','Trung tâm y tế',-185,-110,46,28,22,'medical'),('b','Tòa B · Công nghệ',175,-105,44,32,58,'academic'),('research','Khu nghiên cứu',185,15,46,36,32,'research'),('logistics','Kho vận phía bắc',-180,120,48,32,12,'logistics'),('dorm','Ký túc xá phía đông',165,130,40,36,44,'residential'),('library','Thư viện mở rộng',-45,-195,56,30,18,'library'),('sports','Nhà thi đấu',65,-195,54,30,10,'sports'),('tech','Xưởng kỹ thuật',-180,-200,34,26,36,'technical'),('energy','Trạm năng lượng',250,125,24,24,20,'utility'),('c','Tòa C · Đào tạo',175,-195,32,30,72,'academic')]
buildings=[]
for id,name,x,y,w,d,h,kind in specs:
 buildings.append(dict(id=id,name=name,min=[x-w/2,y-d/2,0],max=[x+w/2,y+d/2,h],height=h,collision_min=[x-w/2-.5,y-d/2-4.5,0],collision_max=[x+w/2+.5,y+d/2+.5,h+2.2],kind=kind,provenance='simulation-extension',floors=round(h/3.6)))
for b in source['buildings']:
 b=dict(b,kind='source',provenance='source-geometry');buildings.append(b)
zones=[dict(id='nfz-assembly',name='Sân tập trung · cấm bay',min=[-90,-102,0],max=[-5,-43,130],reason='Khu tập trung đông người trong kịch bản mô phỏng.'),dict(id='nfz-lab',name='Phòng thí nghiệm nhạy cảm',min=[157,-10,0],max=[213,40,130],reason='Không bay qua khu nghiên cứu; giao ở trạm tiếp nhận bên ngoài.'),dict(id='nfz-energy',name='Vùng bảo vệ trạm điện',min=[230,105,0],max=[270,145,130],reason='Vùng hạn chế quanh hạ tầng năng lượng giả lập.')]
obstacles=[]
# Explicit additional geometry, with deterministic placement away from buildings.
rng=random.Random(87)
for i in range(72):
 for attempt in range(100):
  x=rng.uniform(-275,275);y=rng.uniform(-240,230)
  if abs(x)<108 and abs(y)<138:continue
  if any(b['min'][0]-12<x<b['max'][0]+12 and b['min'][1]-12<y<b['max'][1]+12 for b in buildings):continue
  if any(z['min'][0]-5<x<z['max'][0]+5 and z['min'][1]-5<y<z['max'][1]+5 for z in zones):continue
  break
 else:continue
 h=rng.choice([7,9,12,15,18]);r=rng.uniform(2.5,4)
 obstacles.append(dict(id=f'tree-{i+1}',name=f'Cụm cây {i+1:02}',kind='tree',min=[round(x-r,2),round(y-r,2),0],max=[round(x+r,2),round(y+r,2),h]))
for i,(x,y,h,kind) in enumerate([(-250,-70,48,'mast'),(120,190,38,'mast'),(-125,-200,25,'crane'),(235,-60,34,'crane'),(-130,155,18,'tank'),(115,-145,16,'tank')]):
 obstacles.append(dict(id=f'utility-{i}',name={'mast':'Cột anten','crane':'Cần cẩu thi công','tank':'Bồn kỹ thuật'}[kind]+f' {i+1}',kind=kind,min=[x-5,y-5,0],max=[x+5,y+5,h]))
# One fixed stand per functional block; positions are persisted in the generated asset.
# Plane is the original campus ground surface, not a building/obstacle to fly through.
ground_ids=[o['id'] for o in source['obstacles'] if o['name']=='Plane' and o['max'][2]<5]
solid=[o for o in source['obstacles'] if o['id'] not in ground_ids]+buildings+obstacles+zones
pads=[]
for index,b in enumerate(buildings):
 candidates=[]
 for x in range(-270,271,5):
  for y in range(-235,236,5):
   if any(o.get('collision_min',o['min'])[0]-8<x<o.get('collision_max',o['max'])[0]+8 and o.get('collision_min',o['min'])[1]-8<y<o.get('collision_max',o['max'])[1]+8 for o in solid):continue
   if any((x-p['position'][0])**2+(y-p['position'][1])**2<14**2 for p in pads):continue
   cx=(b['min'][0]+b['max'][0])/2;cy=(b['min'][1]+b['max'][1])/2
   candidates.append(((x-cx)**2+(y-cy)**2,x,y))
 if not candidates:raise RuntimeError('No ground stand for '+b['id'])
 _,x,y=min(candidates)
 pads.append(dict(id=b['id'],code='P-'+b['id'].upper().replace('_','-'),name='Tòa A · Nhà A1' if b['id']=='a1' else b['name'],position=[x,y,.8],surface_z=.25,ground_z=0,building_id=b['id'],role='center' if b['id']=='hub' else 'delivery',stand_size_m=8,uav_center_offset_m=.55,description='Bãi đỗ cố định dưới đất; tiếp cận và hạ cánh theo trục đứng.'))
layout=dict(version='campus-airspace-3',name='UTC · Không phận giao hàng mở rộng',units='simulation metres',georeferenced=False,dimensions_verified=False,source_glb_sha256=source['source_glb_sha256'],bounds=dict(min=[-300,-265,0],max=[300,265,135]),ground_support_ids=ground_ids,clearance_m=6,corridor_width_m=6,levels=[dict(z=35,name='L1 · Tiếp cận thấp',color='#29a9a1'),dict(z=65,name='L2 · Trung chuyển',color='#548ee8'),dict(z=105,name='L3 · Vượt khối cao',color='#aa8cea')],buildings=buildings,obstacles=obstacles,no_fly_zones=zones,pads=pads,grid=dict(x=list(range(-280,281,20)),y=list(range(-245,246,20))),provenance='Original source geometry retained. Added districts, obstacles, no-fly zones and operational routes are designed simulation content, not surveyed campus facts.')
(out/'airspace.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
print(len(buildings),'buildings;',len(obstacles),'additional obstacles;',len(pads),'delivery pads')
