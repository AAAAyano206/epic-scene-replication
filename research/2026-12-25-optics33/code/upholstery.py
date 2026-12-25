"""Use the two seat shells and their existing seams. Keep the dash, steering and column independent."""
def environment33():
    log={}
    for name,base in [('Shoulder upholstery',(.63,.452,.286)),('Meshesleatherwht1_diff',(.535,.34,.182)),('Meshesleatherdark20011_diff',(.101,.065,.044))]:
        leather=bpy.data.materials.get(name)
        if not leather:continue
        tree=leather.node_tree;sh=principled(leather);nodes=tree.nodes
        sc33=sh.inputs['Base Color']
        for lk in list(sc33.links):tree.links.remove(lk)
        sc33.default_value=(*base,1)
        n=nodes.new('ShaderNodeTexNoise');n.inputs['Scale'].default_value=1350;n.inputs['Detail'].default_value=3.0
        g=nodes.new('ShaderNodeNewGeometry')
        tree.links.new(g.outputs['Position'],n.inputs['Vector'])
        bump=nodes.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.00019;bump.inputs['Strength'].default_value=.29
        tree.links.new(n.outputs['Fac'],bump.inputs['Height']);tree.links.new(bump.outputs[0],sh.inputs['Normal'])
        sh.inputs['Roughness'].default_value=.47;sh.inputs['Sheen Weight'].default_value=.135
        log[name]=list(base)
    (dest/'hide-tone.json').write_text(json.dumps(log))
environment33()
