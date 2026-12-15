import bpy
bpy.ops.wm.open_mainfile(filepath='research/2026-12-14-harbor-city/outputs/port.blend')
o=bpy.data.objects['Drive.red']
print([(x.name,x.type) for x in o.children_recursive if x.type=='MESH'][:28])
print([(x.name,x.type) for x in o.children_recursive if x.get('vehicle_wheel')])
print([m.name for m in bpy.data.materials if m.name.startswith('Drive.red')])
print([l.name for l in bpy.data.lights][:30])
