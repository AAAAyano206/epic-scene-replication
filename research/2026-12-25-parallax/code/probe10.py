from pathlib import Path
here=Path(__file__).resolve().parent
base=(here/'rig6.py').read_text().replace("exec(compile(base,str(up),'exec'))","exec(compile(base.split('world=sc.world=')[0],str(up),'exec'))")
exec(compile(base,str(here/'rig6.py'),'exec'))
# Evaluate caliper, front rotor and wheel clearance on the static car.
import bpy,numpy as np
from mathutils import Vector
from collections import Counter
bpy.context.view_layer.update()
for ob in meshes:
 if ob.name not in ('Object_183','Object_185','Object_255','Object_257002'):continue
 for ii,s in enumerate(ob.material_slots):
    faces=[p for p in ob.data.polygons if p.material_index==ii]
    if not faces:continue
    indices=list(set(j for p in faces for j in p.vertices))
    vs=np.array([list(ob.matrix_world@ob.data.vertices[i].co) for i in indices])
    print('SLOT',ob.name,s.material.name,len(vs),vs.min(0).round(4),vs.max(0).round(4),flush=True)
dg=bpy.context.evaluated_depsgraph_get()
for side in [-1,1]:
 for front in [True,False]:
    x,z,r=(1.1792,.329,.340) if front else (-1.4535,.344,.357)
    a=(x-.162 if front else x+.158)
    for level in [z-.072,z-.046,z-.021,z,z+.03,z+.077]:
       items=[]
       for q in np.linspace(-.06,.06,25):
           v=Vector((a+q,side*1.24,level));d=Vector((0.,-side,0.))
           ok,p,n,j,ob,m=bpy.context.scene.ray_cast(dg,v,d)
           if ok and j>=0 and j<len(ob.data.polygons):
               mat=ob.material_slots[ob.data.polygons[j].material_index].material
               items.append((ob.name,mat.name,round(abs(p.y),4)))
       print('RAY',side,front,round(level,4),[(m,round(np.mean([v[2] for v in items if v[1]==m]),4),k) for m,k in Counter(v[1] for v in items).items()])
