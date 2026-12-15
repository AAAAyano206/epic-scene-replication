import bpy
from mathutils import Vector
from pathlib import Path
bpy.ops.wm.open_mainfile(filepath=str(Path('research/2026-12-14-harbor-aftershock/outputs/aftershock.blend').resolve()))
s=bpy.context.scene
s.frame_set(311)
dg=bpy.context.evaluated_depsgraph_get()
for name in ('Drive.black','Drive.silver'):
 ob=bpy.data.objects[name]
 print(name,[(o.name,len(o.data.vertices)) for o in ob.children_recursive if o.type=='MESH' and len(o.data.vertices)>4000][:12])
print([(o.name,o.location[:]) for o in s.objects if o.name.startswith('Damage / black')][:12])
c=s.camera
eye=c.matrix_world.translation
a,b,d,e=c.data.view_frame(scene=s)
print('cam',eye,'corners',a,b,d,e)
def cast(x,y):
 v=c.matrix_world@((a*x+e*(1-x))*(1-y)+(b*x+d*(1-x))*y)-eye
 hit,loc,normal,i,o,mat=s.ray_cast(dg,eye,v.normalized())
 return [o.name, [round(v,2)for v in loc],[round(v,2)for v in normal]] if hit else []
for x in (.36,.62,.675,.71,.77,.807,.86):
 for y in (.162,.54,.63):print(x,y,cast(x,y))
print('lamp',cast(.77,.079))
for x in [15,16,19,24,28,35,42,51]:
 for v in (-1,1):
  hit,loc,normal,i,o,mat=s.ray_cast(dg,(x,52,2),(0,v,0))
  if hit:print(x,v,o.name,list(map(lambda v:round(v,2),loc)))
