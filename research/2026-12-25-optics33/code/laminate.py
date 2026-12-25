"""Keep the physical two shells. Make the inner surface transmit only, retain the outer response."""
def split():
    import bpy,json
    from mathutils import Vector
    log=[]
    for name in ('Object_277','Object_273'):
        ob=bpy.data.objects[name];mesh=ob.data;outer=ob.material_slots[0].material
        inner=bpy.data.materials.new('Interior transmission '+name);inner.use_nodes=True
        t=inner.node_tree;t.nodes.clear()
        tr=t.nodes.new('ShaderNodeBsdfTransparent')
        tr.inputs['Color'].default_value=outer.node_tree.nodes['Glass33 Transmission'].inputs['Color'].default_value
        out=t.nodes.new('ShaderNodeOutputMaterial');t.links.new(tr.outputs[0],out.inputs[0])
        ix=len(mesh.materials);mesh.materials.append(inner)
        transform=ob.matrix_world.to_3x3().inverted().transposed()
        first=0;back=0
        for face in mesh.polygons:
            q=ob.matrix_world@face.center;n=(transform@face.normal).normalized()
            radial=(q-Vector((0.,0.,.57))).normalized()
            if n.dot(radial)<0:face.material_index=ix;back+=1
            else:first+=1
        mesh.update()
        assert min(first,back)>0
        log.append(dict(object=name,front=first,inner=back))
    (dest/'layers.json').write_text(json.dumps(log,indent=1))
split()
