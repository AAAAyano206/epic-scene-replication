"""Spatial glass transmission and a separate steering surround, before light transport."""
def seat_and_glass():
    from mathutils import Vector
    import bpy,bmesh
    coach=bpy.data.objects['Object_245']
    me=coach.data
    # Split only the steering rim. This object also contains car-wide trim, seats and lamps.
    indices=[i for i,s in enumerate(coach.material_slots) if s.material.pass_index==21]
    assert len(indices)==1
    remap={};pts=[];faces=[]
    for f in me.polygons:
        if f.material_index not in indices:continue
        row=[]
        for ix in f.vertices:
            if ix not in remap:
                remap[ix]=len(pts);pts.append(tuple(coach.matrix_world@me.vertices[ix].co))
            row.append(remap[ix])
        faces.append(tuple(row))
    assert len(pts)==1068 and min(p[1] for p in pts)>.18
    rim=skin('Left steering wheel',pts,faces,coach.material_slots[indices[0]].material,coach.pass_index)
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index in indices],context='FACES')
    bm.to_mesh(me);bm.free();me.update()
    round_edges(rim,56.)
    for ob in meshes:
        if ob.name!='Object_277':continue
        for slot in ob.material_slots:
            mat=slot.material;ns=mat.node_tree.nodes;link=mat.node_tree.links.new
            factor=next(n for n in ns if n.type=='MATH' and n.operation=='MULTIPLY')
            factor.inputs[1].default_value=.031
            trans=next(n for n in ns if n.type=='BSDF_TRANSPARENT')
            pos=ns.new('ShaderNodeNewGeometry')
            sep=ns.new('ShaderNodeSeparateXYZ');link(pos.outputs['Position'],sep.inputs[0])
            is_back=ns.new('ShaderNodeMath');is_back.operation='LESS_THAN'
            link(sep.outputs[0],is_back.inputs[0]);is_back.inputs[1].default_value=-.16
            coating=ns.new('ShaderNodeMixRGB')
            coating.inputs[1].default_value=(.891,.940,.919,1)
            coating.inputs[2].default_value=(.415,.475,.435,1)
            link(is_back.outputs[0],coating.inputs[0]);link(coating.outputs[0],trans.inputs[0])
    print('P1 glazing steering vertices',len(pts),'cabin side',round(sum(p[1] for p in pts)/len(pts),3))
seat_and_glass()
