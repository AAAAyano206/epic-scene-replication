"""Probe original tyre triangles against painted fenders, after static loading."""
def evaluate17():
    import bpy,json
    from mathutils.bvhtree import BVHTree
    deps=bpy.context.evaluated_depsgraph_get()
    def triangles(ob,painted=False):
        ev=ob.evaluated_get(deps)
        m=ev.to_mesh()
        v=[ev.matrix_world@vertex.co for vertex in m.vertices]
        t=[tuple(p.vertices) for p in m.polygons if not painted or (ev.material_slots[p.material_index].material and ev.material_slots[p.material_index].material.pass_index==2)]
        ev.to_mesh_clear()
        return v,t
    verts=[];faces=[]
    for obj in bpy.context.scene.objects:
        if obj.type!="MESH":continue
        if not any(s.material and s.material.pass_index==2 for s in obj.material_slots):continue
        v,t=triangles(obj,True)
        faces.extend(tuple(k+len(verts) for k in face) for face in t);verts.extend(v)
    assert faces
    body=BVHTree.FromPolygons(verts,faces)
    out={'painted_faces':len(faces),'wheels':{}}
    for name in ['Object_261','Object_259001','Object_257','Object_255001']:
        v,t=triangles(bpy.data.objects[name])
        tire=BVHTree.FromPolygons(v,t)
        intersections=len(tire.overlap(body))
        out['wheels'][name]={'tri_pairs':intersections,'gap_at_sampled_vertices_mm':round(1000*min(body.find_nearest(x)[3] for x in v),3),
            'outermost_mm':round(max(abs(x.y) for x in v)*1000,2),'lowest_mm':round(min(x.z for x in v)*1000,2)}
    (dest/'clearance.json').write_text(json.dumps(out,indent=1)+'\n')
evaluate17()
