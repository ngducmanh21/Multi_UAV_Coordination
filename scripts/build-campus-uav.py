"""A real-size 3D quadrotor, not a screen-space icon drawn through buildings."""
import bpy
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
def material(name, color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);return m
body=material('Body',(0.95,.72,.25));dark=material('Rotors',(.08,.13,.16))
def box(name, pos, scale, mat):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    o=bpy.context.object;o.name=name;o.scale=scale;o.data.materials.append(mat)
box('Fuselage',(0,0,0),(1,.65,.35),body)
box('Cargo',(0,0,-.35),(.55,.5,.4),dark)
for x in [-1,1]:
    for y in [-1,1]:
        box('Arm',(x/2,y/2,0),(1.3,.12,.12),dark)
        bpy.context.object.rotation_euler.z=(1 if x*y>0 else -1)*.785398
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=.43,depth=.04,location=(x,y,.1))
        bpy.context.object.name='Rotor';bpy.context.object.data.materials.append(dark)
bpy.ops.export_scene.gltf(filepath=str(Path.cwd()/'web/assets/campus/uav.glb'),export_format='GLB')
