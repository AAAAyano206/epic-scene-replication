"""Angle-dependent coating and absorption on the original windows; one IOR per sheet."""
def transmission():
    from math import exp
    done=set()
    for ob in meshes:
        if ob.name not in ('Object_273','Object_277'):continue
        front=ob.name=='Object_277'
        for sl in ob.material_slots:
            mat=sl.material
            if mat.as_pointer() in done:continue
            done.add(mat.as_pointer())
            tree=mat.node_tree;ns=tree.nodes;link=tree.links.new
            gain=next(n for n in ns if n.type=='MATH' and n.operation=='MULTIPLY')
            trans=next(n for n in ns if n.type=='BSDF_TRANSPARENT')
            # Polarisation gain is an exposure choice, not a calibrated glass measurement.
            gain.inputs[1].default_value=.020 if front else .125
            g=ns.new('ShaderNodeNewGeometry');inc=ns.new('ShaderNodeVectorMath');inc.operation='DOT_PRODUCT'
            link(g.outputs['Normal'],inc.inputs[0]);link(g.outputs['Incoming'],inc.inputs[1])
            def op(kind,x,b=0):
                k=ns.new('ShaderNodeMath');k.operation=kind;link(x,k.inputs[0]);k.inputs[1].default_value=b
                return k.outputs[0]
            cosine=op('ABSOLUTE',inc.outputs['Value'])
            # Snell refraction. Oblique rays have a longer path through the tinted interlayer.
            mu2=op('MULTIPLY',op('POWER',cosine,2),1/(1.52*1.52))
            path=op('INVERSE_SQRT',op('ADD',mu2,1-1/(1.52*1.52)))
            absorption=ns.new('ShaderNodeCombineXYZ')
            for chan,density in enumerate((.073,.036,.049) if front else (.215,.131,.155)):
                link(op('EXPONENT',op('MULTIPLY',path,-density)),absorption.inputs[chan])
            if front:
                rear=trans.inputs[0].links[0].from_node
                link(absorption.outputs[0],rear.inputs[1])
                rear.inputs[2].default_value=(.45,.526,.498,1)
            else:link(absorption.outputs[0],trans.inputs[0])
    print('WINDOWS',len(done),flush=True)
    if len(done)!=2:raise RuntimeError('expected independent glazing')
transmission()
