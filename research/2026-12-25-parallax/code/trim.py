"""Restore the existing 323-face letter mesh instead of inventing a caption."""
def separate_script():
    obj=bpy.data.objects['Object_65'];me=obj.data
    coords=np.array([list(obj.matrix_world@v.co) for v in me.vertices])
    ids=[]
    for face in me.polygons:
        c=coords[list(face.vertices)]
        lo,hi=c.min(0),c.max(0)
        if (lo[0]>=-2.1621 and hi[0]<=-2.1360 and lo[1]>=-.0950 and hi[1]<=.1049
                and lo[2]>=.6941-.012 and hi[2]<=.7246-.012):
            ids.append(face.index)
    print('SCRIPT TRIANGLES',len(ids),flush=True)
    if len(ids)!=323:raise ValueError('Rear script cluster changed')
    polished=material('Original raised script',(.62,.604,.54),.225,.78,.24,18)
    me.materials.append(polished)
    for ix in ids:me.polygons[ix].material_index=len(me.materials)-1
    # Restore a grazing reflection and subtle absorption on closed side windows.
    for o in meshes:
        if o.name not in ['Object_273','Object_277']:continue
        for slot in o.material_slots:
            for n in slot.material.node_tree.nodes:
                if n.type=='MATH' and n.operation=='MULTIPLY':n.inputs[1].default_value=.26 if o.name=='Object_273' else .047
                if n.type=='BSDF_TRANSPARENT':n.inputs[0].default_value=(.787,.826,.81,1) if o.name=='Object_273' else (.917,.936,.927,1)
    deck=bpy.data.materials.get('MeshesstitchingCust1_diff')
    if deck:
        p=principled(deck)
        if p and not p.inputs['Base Color'].is_linked:p.inputs['Base Color'].default_value=(.38,.004,.001,1)
separate_script()
