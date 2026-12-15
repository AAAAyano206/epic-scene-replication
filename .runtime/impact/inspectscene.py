import bpy
bpy.ops.wm.open_mainfile(filepath='research/2026-12-14-harbor-city/outputs/port.blend')
for o in bpy.context.scene.objects:
 if not o.parent and not o.name.startswith(('Drive','Park','CAM','Quay','Wharf','BG')): print(o.name,tuple(round(v,1) for v in o.location),tuple(round(v,1) for v in o.dimensions))
print('Roots:',[o.name for o in bpy.context.scene.objects if not o.parent and o.name.startswith(('Drive','Park'))])
print('lights',len(bpy.data.lights))
