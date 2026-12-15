import bpy,numpy as np
from pathlib import Path
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(Path('.runtime/aftershock/muscle-car-import.glb').resolve()))
for o in bpy.context.scene.objects:
 W=np.array(o.matrix_world)
 if o.type=="MESH":
  a=np.empty(len(o.data.vertices)*3,'f');o.data.vertices.foreach_get('co',a)
  p=a.reshape(-1,3)@W[:3,:3].T+W[:3,3]
  print(o.name,o.parent.name, len(p),p.min(0).round(3),p.max(0).round(3))
 else:print(o.name,'empty', W[:3,3].round(3))
print([m.name for m in bpy.data.materials])
