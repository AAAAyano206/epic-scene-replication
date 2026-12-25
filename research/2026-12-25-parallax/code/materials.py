"""Car-paint NDF and real tyre signals. No photographic plates in the render."""
def apply_materials6():
    data=json.loads((here.parent/'inverse.json').read_text())
    pp=principled(paint)
    pp.inputs['Coat Roughness'].default_value=data['coat_roughness']
    pp.inputs['Coat Weight'].default_value=.415*data['gain']
    pp.inputs['Roughness'].default_value=.17
    # Two different sampling regions of the donor tyre UV atlas. Avoid dirt stripes and logos.
    mats=[]
    for label in ['tyre-wall','shoulder-contact']:
        m=material(label,(.02,.02,.02),.65,index=7)
        mats.append(m)
        ns=m.node_tree.nodes;link=m.node_tree.links.new
        sh=principled(m)
        coord=ns.new('ShaderNodeUVMap');coord.uv_map='rubber'
        tex={}
        for name in ['Diffuse','Rough','nor_gl']:
            n=ns.new('ShaderNodeTexImage');n.image=bpy.data.images.load(os.path.abspath('assets/'+name+'.jpg'),check_existing=True)
            if name!='Diffuse':n.image.colorspace_settings.name='Non-Color'
            link(coord.outputs[0],n.inputs['Vector']);tex[name]=n.outputs['Color']
        def scalar(socket):return ns.new('ShaderNodeMath')
        def adjust(source,g,b):
            n=scalar(source);n.operation='MULTIPLY_ADD';link(source,n.inputs[0])
            n.inputs[1].default_value=g;n.inputs[2].default_value=b
            return n.outputs[0]
        d=ns.new('ShaderNodeRGBToBW');link(tex['Diffuse'],d.inputs[0])
        link(adjust(d.outputs[0],.43 if len(mats)==1 else .32,.0095),sh.inputs['Base Color'])
        link(adjust(tex['Rough'],.46,.29),sh.inputs['Roughness'])
        nm=ns.new('ShaderNodeNormalMap');nm.uv_map='rubber';nm.inputs['Strength'].default_value=.215
        link(tex['nor_gl'],nm.inputs['Color']);link(nm.outputs['Normal'],sh.inputs['Normal'])
    for obj in list(sc.objects):
        if obj.type!='MESH':continue
        wall=obj.name in ['Object_255001','Object_257','Object_259001','Object_261']
        tread=obj.name.startswith('Tyre shoulder blocks')
        if not wall and not tread:continue
        mesh=obj.data
        for slot in obj.material_slots:
            if slot.material and slot.material.pass_index==7:
                slot.material=mats[0 if wall else 1]
        uv=mesh.uv_layers.new(name='rubber')
        pts=np.array([tuple(obj.matrix_world@v.co) for v in mesh.vertices])
        front=pts[:,0].mean()>0;side=1 if pts[:,1].mean()>0 else -1
        x,y,z,rr=((1.1792,.816,.329,.340) if front else (-1.4535,.823,.344,.357))
        theta=np.arctan2(pts[:,2]-z,pts[:,0]-x)/(2*np.pi)
        radius=np.hypot(pts[:,0]-x,pts[:,2]-z)
        if wall:
            # A continuous polar sampling annulus on the donor sidewall.
            cr=.069+.032*np.clip((radius-rr+.058)/.055,0,1)
            a=.828+cr*np.cos(theta*2*np.pi);b=.49+cr*np.sin(theta*2*np.pi)
        else:
            a=np.mod(theta,1)*.976+.012;b=.122+(.11*(side*pts[:,1]-y)/.125)
        for f in mesh.polygons:
            for li in f.loop_indices:
                vi=mesh.loops[li].vertex_index;uv.data[li].uv=(float(a[vi]),float(b[vi]))
    print('P1-R7-MATERIAL',data['coat_roughness'],data['gain'],flush=True)
apply_materials6()
