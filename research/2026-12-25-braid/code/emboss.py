"""Mould size markings into the four tyres and raise an invented unit code on the rear board."""
def cast_marks():
    from mathutils.bvhtree import BVHTree
    import math
    graph=bpy.context.evaluated_depsgraph_get()
    def letters(text,width,height,relief):
        curve=bpy.data.curves.new('pilot glyphs','FONT')
        curve.body=text;curve.align_x='CENTER';curve.align_y='CENTER';curve.space_character=1.16
        curve.resolution_u=4;curve.extrude=.028;curve.bevel_depth=.006;curve.bevel_resolution=1
        ob=bpy.data.objects.new('letter assembly',curve);sc.collection.objects.link(ob)
        bpy.context.view_layer.update()
        tmp=ob.evaluated_get(graph)
        me=tmp.to_mesh()
        q=np.array([tuple(v.co) for v in me.vertices]);faces=[tuple(f.vertices) for f in me.polygons]
        tmp.to_mesh_clear();bpy.data.objects.remove(ob,do_unlink=True);bpy.data.curves.remove(curve)
        q=(q-q.min(0))/np.ptp(q,0)-.5;q*=np.array([width,height,relief])
        return q,faces
    labelmat=material('Vulcanised specification ribs',(.021,.0205,.02),.628,.02,.014,39)
    plate=material('Pressed warm white fleet ID',(.555,.562,.538),.35,.29,.12,40)
    result={}
    for key,w in compression['wheels'].items():
        cx,cy,cz=w['loaded_center_world_m'];side=1 if cy>0 else -1
        radius=w['tyre_radius_m'];front=cx>0
        tag='245/30 ZR20' if front else '305/30 ZR20'
        obj=bpy.data.objects[w['tyre_mesh']];tmp=obj.evaluated_get(graph);m=tmp.to_mesh()
        bvh=BVHTree.FromPolygons([tmp.matrix_world@v.co for v in m.vertices],[tuple(f.vertices) for f in m.polygons])
        tmp.to_mesh_clear()
        rays=0
        for idx,(caption,offset,width,height) in enumerate([(tag,-.38,.163,.014),('RADIAL',.92,.083,.0115),('OUTSIDE',-1.55,.086,.010)]):
            vs,fs=letters(caption,width,height,.00138)
            points=[]
            for u,v,h in vs:
                a=offset+u/(radius*.922);r=radius*.922+v
                x=cx-side*r*math.sin(a);z=cz+r*math.cos(a)
                loc,norm,_,_=bvh.ray_cast(Vector((x,cy+.25*side,z)),Vector((0,-side,0)),.23)
                if loc is None or abs(loc.y-cy)<.07:raise ValueError((key,caption,x,z))
                points.append((x,loc.y+side*(h+.00016),z));rays+=1
            label=skin('Tyre lettering '+key+' '+str(idx),points,fs,labelmat,obj.pass_index)
            for poly in label.data.polygons:poly.use_smooth=False
        result[key]=dict(size=tag,surface_rays=rays)
    # Align the embossed test fleet ID with the existing carrier. No photograph or texture.
    letters3,faces=letters('AX 641',.185,.047,.0022)
    dz=.012-drop11
    def platepoint(u,v,w):
        z=.5113+dz+v
        return (-2.2146+.098*(z-dz)-.0014-w,-u,z)
    fleet=skin('Unit identifier',[platepoint(*q) for q in letters3],faces,plate,51)
    for f in fleet.data.polygons:f.use_smooth=False
    (dest/'marks.json').write_text(json.dumps(result,indent=1)+'\n')
cast_marks()
