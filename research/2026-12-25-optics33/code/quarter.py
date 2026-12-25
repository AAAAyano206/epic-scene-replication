"""Separate both small fixed quarter panes from the inherited mixed windshield object."""
def split_quarters():
    import bpy,json
    ob=bpy.data.objects['Object_277'];me=ob.data
    outer=ob.material_slots[0].material.copy();outer.name='Outer fixed quarter pane'
    glossy=outer.node_tree.nodes['Glass33 Single Reflection']
    glossy.inputs['Color'].default_value=(.155,.155,.155,1)
    glossy.inputs['Roughness'].default_value=.176
    outer.node_tree.nodes['Glass33 Transmission'].inputs['Color'].default_value=(.58,.606,.603,1)
    ix=len(me.materials);me.materials.append(outer)
    if batch33=='r36g':
        # Revert the rough outer coating. Replace the lining behind this small fixed insert
        # with an absorptive ceramic backing on its inner surface, not on the open main window.
        glossy.inputs['Roughness'].default_value=.04
        glossy.inputs['Color'].default_value=(.21,.21,.21,1.)
        backing=material('Quarter ceramic backing',(.006,.007,.008),.56,index=9)
        principled(backing).inputs['Specular IOR Level'].default_value=.11
        iy=len(me.materials);me.materials.append(backing)
    vs=[set(),set()];nf=[0,0]
    for face in me.polygons:
        pts=[ob.matrix_world@me.vertices[v].co for v in face.vertices]
        if all(.67<q.x<.92 and abs(q.y)>.74 for q in pts):
            side=int(pts[0].y>0)
            vs[side].update(face.vertices)
            if face.material_index==0:
                nf[side]+=1;face.material_index=ix
            elif batch33=='r36g':face.material_index=iy
    assert [len(x)for x in vs]==[37,37] and nf[0]==nf[1] and nf[0]>0,nf
    me.update()
    (dest/'quarters.json').write_text(json.dumps(dict(vertices=[len(x)for x in vs],outer_faces=nf),indent=1))
split_quarters()
