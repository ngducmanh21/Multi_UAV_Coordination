"""Run with Blender --background --disable-autoexec --python this-file -- [FBX].

Source stays untouched. The web export is centered, without inventing georeferencing.
"""
import bpy
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
source = Path(args[0]) if args else ROOT / "data/raw/utc-campus/utc3_6_7.fbx"
output = ROOT / "web/assets/campus"
output.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(source.resolve()), use_image_search=False)
scene = bpy.context.scene
objects = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
def bounds(items):
    points = [o.matrix_world @ Vector(p) for o in items for p in o.bound_box]
    return [min(p[i] for p in points) for i in range(3)], [max(p[i] for p in points) for i in range(3)]

low, high = bounds(objects)
offset = Vector(((low[0]+high[0])/2, (low[1]+high[1])/2, low[2]))
# Preserve every world transform, including children, then detach hierarchy.
transforms = [(o, o.matrix_world.copy()) for o in objects]
for o, matrix in transforms:
    o.parent = None
    matrix.translation -= offset
    o.matrix_world = matrix
bpy.context.view_layer.update()

images_before = len(bpy.data.images)
seen = {}
for image in list(bpy.data.images):
    if image.packed_file:
        key = (hashlib.sha256(image.packed_file.data).hexdigest(), image.colorspace_settings.name)
        if key in seen:
            image.user_remap(seen[key])
            bpy.data.images.remove(image)
        else:
            seen[key] = image
missing = [i.name for i in bpy.data.images if i.source == 'FILE' and min(i.size) == 0]
if missing:
    raise RuntimeError(f"Source textures missing: {missing}")

names = {'a1':'Nhà A1', 'a4':'Nhà A4', 'a8':'Nhà A8', 'a9':'Nhà A9',
         'a10':'Nhà A10', 'gate':'Cổng trường', 'giang_duong':'Giảng đường',
         'hoi_truong':'Hội trường', 'toa15tang_2':'Tòa 15 tầng',
         'nha_de_xe':'Nhà để xe', 'nha_de_xe_2':'Nhà để xe 2',
         'tennis_volley':'Sân thể thao'}
groups = {}
for o in objects:
    match = re.search(r'_L_(.*?)\.blend', o.name)
    if match and match[1] in names:
        groups.setdefault(match[1], []).append(o)
landmarks = []
for key, items in groups.items():
    a, b = bounds(items)
    landmarks.append({'id':key,'name':names[key], 'center':[(x+y)/2 for x,y in zip(a,b)],
                      'radius': max(12, Vector(b).__sub__(Vector(a)).length/2),
                      'mesh_count':len(items)})

bpy.ops.object.select_all(action='DESELECT')
for o in objects:
    o.select_set(True)
bpy.context.view_layer.objects.active = objects[0]
glb = output / 'utc-campus.glb'
bpy.ops.export_scene.gltf(filepath=str(glb), export_format='GLB', use_selection=True,
    export_apply=True, export_animations=False, export_cameras=False, export_lights=False,
    export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6)
low, high = bounds(objects)
metadata = {
    'name':'Đại học Giao thông Vận tải · Campus 3D',
    'source_file': source.name,
    'source_url':'https://drive.google.com/file/d/1qj6i76pP8vpnU3hamC1jUIHLgkKir3W_/view',
    'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    'glb_sha256':hashlib.sha256(glb.read_bytes()).hexdigest(),
    'glb_bytes':glb.stat().st_size, 'mesh_count':len(objects),
    'vertices':sum(len(o.data.vertices) for o in objects),
    'image_count_before':images_before, 'image_count':len(bpy.data.images),
    'bounds':{'min':low,'max':high}, 'source_offset':list(offset),
    'coordinate_system':'source-local; Blender Z-up to glTF Y-up',
    'georeferenced':False, 'dimensions_verified':False,
    'landmarks':landmarks, 'blender_version':bpy.app.version_string,
    'notes':['Layout and geometry from supplied FBX; no invented building placements.',
             'Embedded source textures preserved; byte-identical images deduplicated.',
             'Source Blender references 13 missing libraries; self-contained FBX used instead.',
             'Not a surveyed or flight-certified obstacle model.']
}
(output/'metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2),encoding='utf-8')

# A self-contained editable derivative; never overwrite the downloaded source.
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'runs/utc-campus-ready.blend'))

center = (Vector(low)+Vector(high))/2
radius = (Vector(high)-Vector(low)).length/2
camera_data=bpy.data.cameras.new('CampusPreview')
camera=bpy.data.objects.new('CampusPreview',camera_data)
scene.collection.objects.link(camera)
camera.location=center+Vector((1.15,-1.35,1.15))*radius
camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
camera_data.type='ORTHO'
camera_data.ortho_scale=radius*2.25
camera_data.clip_end=10000
scene.camera=camera
scene.render.engine='CYCLES'
scene.cycles.samples=16
scene.cycles.use_denoising=True
scene.world=bpy.data.worlds.new('CampusWorld')
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value=(0.7,0.8,0.95,1)
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value=0.6
sun_data=bpy.data.lights.new('Sun','SUN');sun_data.energy=2.2;sun_data.angle=math.radians(20)
sun=bpy.data.objects.new('Sun',sun_data);scene.collection.objects.link(sun)
sun.rotation_euler=(math.radians(25),math.radians(-20),math.radians(-30))
scene.render.resolution_x=1440;scene.render.resolution_y=1080;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.filepath=str(output/'preview.png')
bpy.ops.render.render(write_still=True)
print('CAMPUS_READY',glb.stat().st_size,len(objects),len(bpy.data.images))
