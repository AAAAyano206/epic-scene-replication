"""Smooth only same-patch normals. Keep evaluated vertex positions and silhouette exactly."""
def refine_surfaces():
    import bpy, numpy as np
    def unit(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-9)
    dg=bpy.context.evaluated_depsgraph_get();rows=[]
    for ob in list(sc.objects):
        if ob.type!='MESH' or len(ob.material_slots)!=1 or ob.material_slots[0].material!=paint or len(ob.data.polygons)<28:continue
        me=bpy.data.meshes.new_from_object(ob.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        e=np.empty(2*len(me.edges),np.int32);me.edges.foreach_get('vertices',e)
        aa,bb=e.reshape((-1,2)).T
        x=np.r_[aa,bb];y=np.r_[bb,aa]
        def vec(attr):
            out=np.empty(3*len(me.vertices),np.float32);me.vertices.foreach_get(attr,out);return out.reshape((-1,3)).astype(float)
        n=unit(vec('normal'));p=vec('co')
        corners=np.array([tuple(q.vector) for q in me.corner_normals])
        v=np.empty(len(me.loops),np.int32);me.loops.foreach_get('vertex_index',v)
        dist=np.linalg.norm(p[x]-p[y],axis=1)
        cos=np.sum(n[x]*n[y],axis=1).clip(-1,1)
        w=np.exp((cos-1.)/.008)*np.clip(np.median(dist)/(dist+1e-7),.25,2.5)
        w[cos<.968]=0
        result=n.copy()
        def sum_edge(vals):return np.bincount(x,weights=vals,minlength=len(p))
        mass=sum_edge(w)[:,None]+1e-9
        for k in range(10):
            nb=np.column_stack([sum_edge(w*result[y,j])for j in range(3)])/mass
            result=unit(.105*n+.24*result+.655*nb)
        angle=np.arccos((result*n).sum(1).clip(-1.,1.))
        delta=(result-n)*np.minimum(1,.052/(angle+1e-6))[:,None]
        stop=np.sum(corners*n[v],axis=1)<.993
        corrected=unit(corners+delta[v]);corrected[stop]=corners[stop]
        ob.modifiers.clear();ob.data=me;me.normals_split_custom_set(corrected.tolist())
        assert np.array_equal(p,vec('co'))
        rows.append(dict(name=ob.name,vertex_count=len(n),protected=int(stop.sum()),median_deg=float(np.rad2deg(np.median(angle))),vertex_shift=0))
    bpy.context.view_layer.update()
    assert rows
    (dest/'normals.json').write_text(json.dumps(rows,indent=1))
refine_surfaces()
def configure33(idx):
    import bpy,json
    # Read-only geometric ray diagnostics. Record the first four pieces on each path.
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get();hits={}
    for u,vv in [(.638,.559),(.647,.565),(.586,.538),(.481,.543),(.403,.551),(.501,.71)]:
        v=cam.matrix_world.to_quaternion()@Vector(((u-.5)*36,(.5-vv)*20.25,-50)).normalized()
        p=cam.matrix_world.translation.copy();row=[]
        for _ in range(5):
            ok,q,normal,j,ob,matrix=sc.ray_cast(dg,p,v)
            if not ok:break
            mat=ob.material_slots[ob.data.polygons[j].material_index].material.name if 0<=j<len(ob.data.polygons)and ob.material_slots else ''
            row.append([ob.name,mat,[round(z,4) for z in q]])
            p=q+v*.0001
        hits[str((u,vv))]=row
    (dest/'probe.json').write_text(json.dumps(hits,indent=1))
