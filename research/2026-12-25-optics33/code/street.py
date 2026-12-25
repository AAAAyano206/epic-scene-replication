"""Two-sided street projection. A fitted roadside depth envelope, not surveyed street geometry."""
def explicit_street():
    import bpy,json
    from math import sin,cos,radians
    # Equirectangular vanishing point around u=.511. Turn the proxy and map together.
    delta=radians(-4-a.yaw)
    def world_pt(x,y,z):return (x*cos(delta)-y*sin(delta),x*sin(delta)+y*cos(delta),z)
    bounds=[(-24,4.1),(-15.5,4.15),(-10.3,3.99),(-6.3,3.98),(-3,4.05),(-1.3,4.08),(1.15,3.83),(1.7,2.92),(5.9,2.92),(7.,2.96),(10,3.05),(14.,3.05),(24.,3.14)]
    cross=[(-24,4.56),(-17.,4.48),(-13,4.46),(-6.,4.45),(0.,4.44),(5.,4.47),(8.5,4.48),(9.,3.19),(15.,3.19),(24.,3.19)]
    # Retain far cylinder as the termination of parallel kerbs.
    mat=shell.data.materials[0].copy();mat.name='Roadside projection / cutaway'
    tree=mat.node_tree;nodes=tree.nodes;link=tree.links.new
    orig=nodes['Material Output'].inputs[0];src=orig.links[0].from_socket
    mix=nodes.new('ShaderNodeMixShader');trans=nodes.new('ShaderNodeBsdfTransparent')
    link(nodes.new('ShaderNodeNewGeometry').outputs['Backfacing'],mix.inputs[0])
    link(src,mix.inputs[1]);link(trans.outputs[0],mix.inputs[2]);link(mix.outputs[0],orig)
    for sign,vals in [(1,bounds),(-1,cross)]:
        v=[];f=[]
        for x,y in vals:
            v.extend([world_pt(x,y*sign,-.004),world_pt(x,y*sign,45)])
            if len(v)>2:
                j=len(v)-4;face=(j,j+2,j+3,j+1)
                f.append(face if sign==1 else face[::-1])
        mesh=bpy.data.meshes.new('Roadside envelope');mesh.from_pydata(v,[],f);mesh.update()
        obj=bpy.data.objects.new('Roadside depth',mesh);sc.collection.objects.link(obj)
        obj.visible_diffuse=False;obj.visible_shadow=False;obj.visible_volume_scatter=False
        obj.data.materials.append(mat)
    (dest/'street.json').write_text(json.dumps(dict(positive=bounds,negative=cross,rotation_deg=-4-a.yaw,mode='one-sided visual proxy'),indent=1))
explicit_street()
