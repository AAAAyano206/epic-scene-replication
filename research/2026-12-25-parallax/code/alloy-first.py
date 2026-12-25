"""Wheel material test. The source rim, glazing, other trim and all faces remain fixed."""
def rework_wheels():
    import bpy
    # Chrome_0 and Gloss_Black also occur on the body. Split slots only on the wheel carriers.
    silver=material('Brushed cut face',(.62,.605,.57),.218,.86,.13,5)
    silver_bsdf=principled(silver)
    if 'Anisotropic IOR Level' in silver_bsdf.inputs:silver_bsdf.inputs['Anisotropic IOR Level'].default_value=.24
    black=material('Wheel graphite',(.0055,.0057,.0064),.198,.44,.47,4)
    red=material('Heat enamel',(.795,.016,.008),.20,.105,.46,6)
    count=0
    for ob in meshes:
        if ob.name not in ('Object_183','Object_185','Object_255','Object_257002'):continue
        for sl in ob.material_slots:
            if not sl.material:continue
            target={'Chrome_0':silver,'Gloss_Black':black,'Caliper_Color':red}.get(sl.material.name)
            if target:
                sl.link='OBJECT';sl.material=target;count+=1
    if count<8:raise ValueError('wheel material target count '+str(count))
    for m in [rotor,bpy.data.materials['C-SiC']]:
        p=principled(m);ns=m.node_tree.nodes;connect=m.node_tree.links.new
        p.inputs['Metallic'].default_value=.33
        def sample(freq):
            pos=ns.new('ShaderNodeNewGeometry')
            noise=ns.new('ShaderNodeTexNoise')
            noise.inputs['Scale'].default_value=freq;noise.inputs['Detail'].default_value=2.5
            connect(pos.outputs['Position'],noise.inputs['Vector'])
            return noise.outputs[0]
        def adjust(src,k,b):
            node=ns.new('ShaderNodeMath');node.operation='MULTIPLY_ADD'
            node.inputs[1].default_value=k;node.inputs[2].default_value=b
            connect(src,node.inputs[0]);return node.outputs[0]
        grit=sample(136.);patch=sample(27.)
        mix=ns.new('ShaderNodeMixRGB');mix.inputs[0].default_value=.36
        connect(grit,mix.inputs[1]);connect(patch,mix.inputs[2])
        value=adjust(mix.outputs[0],.62,-.146)
        mx=ns.new('ShaderNodeClamp');mx.inputs['Min'].default_value=.023
        mx.inputs['Max'].default_value=.31;connect(value,mx.inputs[0])
        connect(mx.outputs[0],p.inputs['Base Color'])
        connect(adjust(grit,.51,.188),p.inputs['Roughness'])
    print('Wheel split slots',count,flush=True)
rework_wheels()
