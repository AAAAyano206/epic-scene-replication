exec(open('.runtime/cascade/probe.py').read().split("print(s.statistics")[0])
from mathutils import Vector
for k in ['silver','black','amber']:
 r=s.objects['Drive.'+k];inv=r.matrix_world.inverted()
 for o in r.children_recursive:
  if o.type=='MESH' and any(x in o.name.lower() for x in ('bonnet','glass_wind','bumpers','boot_body','driver','mirror_l','grille','headlamp','hood','beam')):
   pts=[inv@o.matrix_world@Vector(p) for p in o.bound_box]
   print(o.name,'bounds',*[tuple(round(fn(a),3) for a in zip(*pts)) for fn in (min,max)],'shapes',len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0)
print('markers',len(s.timeline_markers))
print('lanterns',[(l.name,l.energy) for l in bpy.data.lights if 'lantern' in l.name][:4])
print('grd',[(m.name) for m in bpy.data.materials if any(q in m.name.lower() for q in ('wet','asphalt','lamp','sign','lamp','lantern'))][:30])
