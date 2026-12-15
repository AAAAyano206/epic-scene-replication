import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(__import__('pathlib').Path('.runtime/tracking/car.glb').resolve()))
for o in bpy.context.scene.objects:
 if o.type=='MESH':
  vs=[o.matrix_world@Vector(q) for q in o.bound_box];print(o.name,len(o.data.polygons),[m.name for m in o.data.materials],*[tuple(round(f([a[i] for a in vs]),4) for i in range(3)) for f in (min,max)])
