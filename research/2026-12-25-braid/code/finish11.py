"""Spatially coherent black clearcoat; reflection direction comes from the shared HDR world."""
def clearcoat():
    sh=principled(paint)
    t=paint.node_tree;ns=t.nodes;link=t.links.new
    # Preserve measured lobe width on a transparent dielectric over a dark substrate.
    spec=json.loads((here.parent/'inverse.json').read_text())
    sh.inputs['Metallic'].default_value=.27
    sh.inputs['Base Color'].default_value=(.0038,.0041,.0045,1)
    sh.inputs['Coat Roughness'].default_value=spec['coat_roughness']
    sh.inputs['Coat Weight'].default_value=.51*spec['gain']
    sh.inputs['Coat IOR'].default_value=1.49
    pos=ns.new('ShaderNodeNewGeometry').outputs['Position']
    def texture(scale):
        n=ns.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=2.7;link(pos,n.inputs['Vector'])
        return n.outputs['Fac']
    def vary(f,a,b):
        n=ns.new('ShaderNodeMath');n.operation='MULTIPLY_ADD'
        link(f,n.inputs[0]);n.inputs[1].default_value=a;n.inputs[2].default_value=b
        return n.outputs[0]
    link(vary(texture(13.),.069,.093),sh.inputs['Roughness'])
    for freq,depth,strength,target in [(315.,.000023,.23,'Normal'),(90.,.000028,.18,'Coat Normal')]:
        node=ns.new('ShaderNodeBump')
        node.inputs['Strength'].default_value=strength;node.inputs['Distance'].default_value=depth
        link(texture(freq),node.inputs['Height']);link(node.outputs[0],sh.inputs[target])
    print('PAINT DERIVED',spec['coat_roughness'],spec['gain'],flush=True)
clearcoat()
