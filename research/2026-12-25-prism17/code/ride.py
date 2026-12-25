"""Keep every wheel rigid. Estimate the smallest feasible shared ride height on the stationary car."""
def ride17():
    import bpy,json
    from mathutils import Vector,Matrix
    from mathutils.bvhtree import BVHTree
    deps=bpy.context.evaluated_depsgraph_get()
    obs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    g=json.loads((dest/'geometry.json').read_text())
    fixed={x['name'] for w in g['wheels'].values() for x in w['included_parts']}
    moving=[o for o in obs if o.name not in fixed and max(o.dimensions)<5.0]
    assert all(o.name in fixed for o in obs if o.name.startswith('Tyre '))
    def bvh(objects,painted):
        vs=[];fs=[]
        for ob in objects:
            ev=ob.evaluated_get(deps)
            if painted and not any(s.material and s.material.pass_index==2 for s in ev.material_slots):continue
            m=ev.to_mesh()
            for p in m.polygons:
                ma=ev.material_slots[p.material_index].material if painted else None
                if not painted or (ma and ma.pass_index==2):fs.append(tuple(i+len(vs) for i in p.vertices))
            vs.extend(ev.matrix_world@v.co for v in m.vertices);ev.to_mesh_clear()
        assert vs and fs
        return vs,fs
    v,f=bvh(moving,True)
    wheels=[bpy.data.objects[x['name']] for w in g['wheels'].values() for x in w['included_parts'] if x['role'] in ('tyre','shoulder_blocks','sidewall_bead','sidewall_relief_vertices','lettering')]
    tv,tf=bvh(list(set(wheels)),False)
    tyre=BVHTree.FromPolygons(tv,tf)
    trials=[]
    for mm in range(0,31,2):
        dz=Vector((0,0,mm*.001))
        body=BVHTree.FromPolygons([a+dz for a in v],f)
        hits=len(tyre.overlap(body))
        gap=None if hits else min(body.find_nearest(x)[3] for x in tv)*1000
        trials.append([mm,hits,gap])
        if not hits and gap>=6:break
    else:raise ValueError(trials)
    before={o:o.matrix_world.copy() for o in obs}
    def depth(o):return 0 if o.parent is None else depth(o.parent)+1
    for ob in sorted(obs,key=depth):
        ob.matrix_world=Matrix.Translation(dz)@before[ob] if ob in moving else before[ob]
    bpy.context.view_layer.update()
    err=max(abs((o.matrix_world.translation-before[o].translation-(dz if o in moving else Vector((0,0,0)))).length) for o in obs)
    assert err<1e-5
    (dest/'ride.json').write_text(json.dumps(dict(chassis_delta_mm=mm,sweep_mm_hits_gap=trials,
        moved=len(moving),fixed=len(fixed),excluded=[o.name for o in obs if o not in moving and o.name not in fixed],
        max_translation_error_m=err),indent=1)+'\n')
ride17()
