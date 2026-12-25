"""Identify actual rear script surfaces by tracing camera rays before retouch."""
import sys,json
from pathlib import Path
up=Path(__file__).with_name('scene.py')
if not up.exists():up=up.parents[2]/'2026-12-25-helios/code/scene.py'
__file__=str(up)
exec(compile(up.read_text().split("world=sc.world=")[0],str(up),'exec'))
sc=bpy.context.scene
dg=bpy.context.evaluated_depsgraph_get()
counts={}
for z in np.linspace(.655,.765,66):
    for y in np.linspace(-.135,.135,140):
        v=Vector((-7.,0,.80))
        d=(Vector((-2.16,y,z))-v).normalized()
        ok,hit,n,idx,o,m=sc.ray_cast(dg,v,d)
        if not ok:continue
        mat=o.material_slots[o.data.polygons[idx].material_index].material
        key=o.name+' '+mat.name
        counts.setdefault(key,[]).append([*hit,idx])
for k,ls in counts.items():
    u=np.array(ls)
    print('HIT',k,len(ls),u.min(0).round(5),u.max(0).round(5),len(np.unique(u[:,3])),flush=True)
    mat=bpy.data.materials.get(k.split(' ')[1])
    if mat and mat.node_tree:
        print('NODES',[(v.type,v.image.name if v.type=='TEX_IMAGE' and v.image else '-') for v in mat.node_tree.nodes][:16],flush=True)
for objname in ['Object_65']:
    o=bpy.data.objects[objname];q=np.array([list(o.matrix_world@v.co) for v in o.data.vertices])
    rem=set();adj={}
    for f in o.data.polygons:
        samples=q[list(f.vertices)];center=samples.mean(0)
        if not(center[0]<-2.07 and abs(center[1])<.19 and .653<center[2]<.773):continue
        rem.add(f.index)
        for v in samples:adj.setdefault(tuple(v.round(4)),set()).add(f.index)
    while rem:
        ix=rem.pop();batch={ix};pending=[ix]
        while pending:
            for v in q[list(o.data.polygons[pending.pop()].vertices)]:
                touch=adj[tuple(v.round(4))]&rem
                batch.update(touch);pending.extend(touch);rem-=touch
        coords=q[[v for n in batch for v in o.data.polygons[n].vertices]]
        if len(batch)>4:print('CLUSTER',ix,len(batch),coords.min(0).round(4),coords.max(0).round(4),flush=True)
