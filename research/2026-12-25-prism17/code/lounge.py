"""Use the existing front-seat panel boundaries. Change the actual BRDF, never the RGB output."""
def two_tone():
    import bpy,json
    ob=bpy.data.objects['Object_245']
    changed=[]
    if stage17 in ("upholstery","keyed","section"):
        src=bpy.data.materials["Meshesleatherwht1_diff"]
        panel=src.copy();panel.name="Shoulder upholstery";panel.pass_index=10
        sh=principled(panel);socket=sh.inputs["Base Color"]
        for connection in list(socket.links):panel.node_tree.links.remove(connection)
        socket.default_value=(.76,.75,.728,1)
        ix=len(ob.material_slots);ob.data.materials.append(panel)
        totals=[0,0]
        for p in ob.data.polygons:
            if ob.material_slots[p.material_index].material.name!="Meshescarbontranslucidecar1_diff":continue
            x,y,z=ob.matrix_world@p.center
            if -.615<x<-.1 and .125<abs(y)<.66 and .54<z<1.02:
                p.material_index=ix;totals[int(y>0)]+=1
        assert min(totals)>0,totals
        changed.append(dict(index=ix,faces=totals));ob.data.update()
    for idx,s in enumerate(ob.material_slots):
        if stage17 in ("upholstery","keyed","section"):break
        m=s.material
        if not m or m.name!='Meshesleatherwht1_diff':continue
        panel=m.copy();panel.name='EVO ivory insert';s.link='OBJECT';s.material=panel
        sh=principled(panel);socket=sh.inputs['Base Color']
        for connection in list(socket.links):panel.node_tree.links.remove(connection)
        socket.default_value=(.76,.75,.728,1)
        changed.append(dict(index=idx,faces=sum(f.material_index==idx for f in ob.data.polygons)))
    assert changed
    out=dict(seat_faces=changed)
    if stage17 in ("bounce","keyed"):
        # Fixed to the stage, never follows the camera. A test of a large soft source outside the car.
        from mathutils import Vector
        key=bpy.data.lights.new('outside soft source','AREA');key.shape='RECTANGLE'
        key.size=2.1;key.size_y=1.3;key.energy=420;key.color=(.968,.981,1)
        a=bpy.data.objects.new('outside soft source',key);sc.collection.objects.link(a)
        a.location=(1.55,.38,2.31)
        a.rotation_euler=(Vector((-.34,0,.93))-a.location).to_track_quat('-Z','Y').to_euler()
        a.visible_glossy=False
        out['soft_source_watts']=key.energy
    (dest/'lounge.json').write_text(json.dumps(out,indent=1)+'\n')
two_tone()
