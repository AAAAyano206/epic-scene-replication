"""Use the seat insert already modelled. Keep all leather texture connections."""
def seat_tone():
    for name,k in [('Meshesleatherdark20011_diff',2.25),('Meshesleatherwht1_diff',6.25)]:
        m=bpy.data.materials[name];tree=m.node_tree;p=principled(m);i=p.inputs['Base Color']
        q=tree.nodes.new('ShaderNodeVectorMath');q.operation='SCALE';q.inputs['Scale'].default_value=k
        if i.is_linked:tree.links.new(i.links[0].from_socket,q.inputs[0])
        else:q.inputs[0].default_value=i.default_value[:3]
        tree.links.new(q.outputs[0],i)
seat_tone()
