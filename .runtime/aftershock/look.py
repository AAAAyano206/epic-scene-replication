import bpy
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path('research/2026-12-14-harbor-impact/outputs/breakaway-final.blend').resolve()))
for name in ['red','black','silver','bus','amber']:
 r=bpy.data.objects['Drive.'+name]
 l=list(r.children_recursive)
 print(name,r.type, len(l), r.scale[:],len([o for o in l if o.type=='MESH']))
 print('mats',[(m.name,m.get('vehicle_role','')) for m in {m.material for o in l if o.type=='MESH' for m in o.material_slots if m.material}][:52])
 print('children',[(o.name,o.type,round(o.location.z,2)) for o in r.children][:30])
print('lights',len(bpy.data.lights))
