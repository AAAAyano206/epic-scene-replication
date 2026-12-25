def shell_info():
    import bpy,bmesh
    for name in ('Object_277','Object_273'):
        ob=bpy.data.objects[name];bm=bmesh.new();bm.from_mesh(ob.data)
        left=set(bm.verts)
        while left:
            seen=set();q=[left.pop()]
            while q:
                k=q.pop()
                if k in seen:continue
                seen.add(k)
                for e in k.link_edges:q.append(e.other_vert(k))
            left-=seen
            w=[ob.matrix_world@k.co for k in seen]
            print('PART',name,len(w),*[tuple(round(f(v[j]for v in w),4) for j in range(3))for f in [min,max]])
        bm.free()
shell_info()
