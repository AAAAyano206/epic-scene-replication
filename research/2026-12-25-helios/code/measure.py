import builtins
def print(*args):builtins.print(*args,flush=True)
# Inspect hits at wheel, two seats and exhaust in rig coordinates.
dg=bpy.context.evaluated_depsgraph_get()
for point in [(0,.36,.96),(0,-.36,.92),(.322,.37,.852),(-.08,.34,.913)]:
 for start in [(7,0,.82),(5.67,4.43,.86),(0,8.6,.82),(-5.75,4.5,.88)]:
    x=Vector(start);d=(Vector(point)-x).normalized()
    seq=[]
    for _ in range(12):
        ok,v,n,ix,o,mx=sc.ray_cast(dg,x,d)
        if not ok or (Vector(point)-v).dot(d)<-.19:break
        mat=o.material_slots[o.data.polygons[ix].material_index].material
        seq.append((o.name[7:],mat.name,round(v.z,3)))
        x=v+.00025*d
    print(point,start,seq)
for o in meshes:
    if o.name not in ['Object_245','Object_255','Object_183']:continue
    rr={}
    for f in o.data.polygons:
        m=o.material_slots[f.material_index].material.name
        for idx in f.vertices:
            v=o.matrix_world@o.data.vertices[idx].co
            if o.name=='Object_245' and (v.x<-2.02 and .267<v.y<.48 and .37<v.z<.66 or v.x<-2.02 and abs(v.y)<.125 and .67<v.z<.75) or o.name!='Object_245' and math.hypot(v.x-(1.179 if o.name=='Object_183' else -1.453),v.z-(.34 if o.name=='Object_183' else .357))<.092:
                rr.setdefault(m,[]).append(list(v))
    for m,verts in rr.items():
        pts=np.array(verts);print(o.name,m,len(pts),pts.min(0).round(4),pts.max(0).round(4), sorted(set(pts[:,0].round(3)))[:16])
raise SystemExit
