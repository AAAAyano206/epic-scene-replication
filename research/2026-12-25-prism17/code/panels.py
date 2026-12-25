def panels17():
    from mathutils.bvhtree import BVHTree
    import bpy,json
    ob=bpy.data.objects['Object_245']
    tree=BVHTree.FromObject(ob,bpy.context.evaluated_depsgraph_get())
    v=[ob.matrix_world@p.co for p in ob.data.vertices]
    tree=BVHTree.FromPolygons(v,[list(f.vertices) for f in ob.data.polygons])
    names={};rows=[]
    for z in [1.06-.02*i for i in range(24)]:
        s=''
        for j in range(59):
            co,n,k,_=tree.ray_cast((.34,.10+j*.01,z),(-1.,0.,0.))
            if co is None or co.x<-.61 or co.x>-.11:s+=' ';continue
            m=ob.material_slots[ob.data.polygons[k].material_index].material.name
            if m not in names:names[m]=chr(ord('A')+len(names))
            s+=names[m]
        rows.append(f'{z:.2f} {s.rstrip()}')
    (dest/'panels.txt').write_text('\n'.join(rows)+'\n'+str(names)+'\n')
panels17()
