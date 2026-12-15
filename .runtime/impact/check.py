import bpy, numpy as np
import motors, coach
bpy.ops.wm.read_factory_settings(use_empty=True)
for r in [motors.make('black'),motors.make('silver'),coach.make()]:
 bpy.context.view_layer.update()
 print('root',r.name,r.matrix_world)
 allp=[]
 for o in r.children_recursive:
  if o.get('wheel_radius') is not None:print(o.name,o.rotation_mode,tuple(o.matrix_world.translation),o.get('wheel_radius'))
  if o.type!='MESH':continue
  p=np.empty(len(o.data.vertices)*3,'f')
  o.data.vertices.foreach_get('co',p)
  m=np.array(o.matrix_world)
  p=p.reshape(-1,3)@m[:3,:3].T+m[:3,3]
  if len(p)==0:continue
  allp.append(p)
  if o.name.lower().endswith('body') or any(v.material and v.material.get('vehicle_role') in ['headlight','taillight'] for v in o.material_slots):
   print(o.name,np.round(p.min(0),2),np.round(p.max(0),2),[v.material.name for v in o.material_slots if v.material][:14])
 p=np.vstack(allp)
 print('BBOX',np.round(p.min(0),3),np.round(p.max(0),3),np.round(np.quantile(p,[.01,.99],axis=0),3))
