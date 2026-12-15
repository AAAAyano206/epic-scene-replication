import bpy, numpy as np
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path('research/2026-12-14-harbor-impact/outputs/breakaway-final.blend').resolve()))
for m in bpy.data.materials:
 if m.name in ['glass','glass.001','tire','rim_machined','Drive.red.paint.001','Drive.red.glass','Drive.black.paint.001','Drive.silver.paint.001','Drive.black.taillight.001','lamp_red_body.002','paint_body.002','glass.002','Drive.red.rubber']:
  bs=m.node_tree.nodes.get('Principled BSDF')
  if bs:
   print(m.name, np.round(bs.inputs['Base Color'].default_value[:3],3),[round(bs.inputs[k].default_value,3) for k in ('Metallic','Roughness','Transmission Weight','Alpha','IOR','Emission Strength')], [k.name for k in bs.inputs if k.links])
print('blackbody')
for o in bpy.data.objects['Drive.black'].children_recursive:
 if o.type=='MESH':print(o.name,[s.material.name for s in o.material_slots if s.material][:12])
print('people',[(o.name, o.type) for o in bpy.data.objects if 'walk' in o.name.lower() or 'pedestrian' in o.name.lower()][:7])
