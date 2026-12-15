from pathlib import Path
import bpy,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=str(Path('research/2026-12-14-harbor-aftershock/outputs/optics.blend').resolve()))
s=bpy.context.scene
r=bpy.data.objects['Drive.black']
for f in [1,164]:
 s.frame_set(f);g=bpy.context.evaluated_depsgraph_get()
 ob=bpy.data.objects['Drive.black.body'].evaluated_get(g)
 tr=r.matrix_world.inverted()@ob.matrix_world
 bv=BVHTree.FromPolygons([tr@v.co for v in ob.data.vertices],[p.vertices[:] for p in ob.data.polygons])
 for side in [1,-1]:
  print(f,side)
  for z in [.28,.38,.48,.58,.64,.72,.81,.90,.96,1.04,1.10]:
   def depth(x):
    p,n,i,d=bv.ray_cast((x,3*side,z),(0,-side,0))
    if p:return (round(p.y,3),ob.data.polygons[i].material_index)
    return '-'
   print(z,[depth(x) for x in [0,.22,.4,.6,.76,.87,.94]])
print([(i,m.material.name) for i,m in enumerate(ob.material_slots)])
for o in [o for o in s.objects if o.name.startswith('Walker')]:
 if -15<o.location.y<60:print(o.name,np.array(o.location).round(2))
