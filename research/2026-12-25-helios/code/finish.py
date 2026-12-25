"""Exterior revision. One car in world coordinates, independent of camera."""
for o in meshes:
    if len(o.material_slots)==1 and o.material_slots[0].material.name=='Huracan_EVO_Paint':
        for md in list(o.modifiers):
            if md.name=='contour subdivision':o.modifiers.remove(md)
    if o.name in ('Object_255','Object_257002'):
        vs={idx for f in o.data.polygons if o.material_slots[f.material_index].material.name=='Caliper_Color' for idx in f.vertices}
        sign=1 if o.name=='Object_257002' else -1
        # The carrier of this rear mesh sat 10 mm inside the face of the disc.
        delta=o.matrix_world.inverted().to_3x3() @ Vector((0,.028*sign,0))
        for idx in vs:o.data.vertices[idx].co+=delta
        o.data.update()
    if o.name in ('Object_273','Object_277'):
        for slot in o.material_slots:
            nodes=slot.material.node_tree.nodes
            for node in nodes:
                if node.type=='MATH' and node.operation=='MULTIPLY':node.inputs[1].default_value=.067
                if node.type=='BSDF_TRANSPARENT':node.inputs[0].default_value=(.888,.922,.917,1)
for o in list(sc.objects):
    if o.name.startswith('Center shield'):
        # Dark inset inside gold enamel border.
        center=o.matrix_world@sum((v.co for v in o.data.vertices),Vector())/len(o.data.vertices)
        side=1 if center.y>0 else -1
        points=[tuple(center+.82*(v.co-center)+Vector((0,.0005*side,0))) for v in o.data.vertices]
        skin('Enamel',points,[tuple(range(6))],cap,o.pass_index)
for side in [-1,1]:
    for front in [True,False]:
        x,z,r=(1.1792,.340,.340) if front else (-1.4535,.357,.357)
        cy=(.816 if front else .823)*side
        ident=71+int(front)*2+int(side>0)
        def tread(t,y,rr):
            return (x+rr*cos(t),cy+side*y,max(.0002,z+rr*sin(t)))
        pts=[];faces=[]
        for k in range(84):
            t0=2*pi*k/84+.002*sin(2*pi*11*k/84)
            for j,(u,v) in enumerate([(-.098,-.061),(-.055,-.016),(-.011,.023),(.030,.059),(.064,.106)]):
                base=len(pts)
                for l in range(3):
                    y=u+(v-u)*l/2
                    radius=r-.0003-.006*(abs(y)/.106)**5
                    start=t0+((y-.062)*.43 if j>=3 else 0)
                    for dt,dr in [(0,-.006),(.004,.0001),(.007,.00045),(.063,.00045),(.067,.0001),(.071,-.006)]:
                        pts.append(tread(start+dt,y,radius+dr))
                for l in range(2):
                    for q in range(5):
                        f=base+l*6+q;faces.append((f,f+1,f+7,f+6))
        skin('Tyre shoulder blocks',pts,faces,rubber,ident)
setp(paint,(.0016,.0017,.00195),.127,.72,.415)
setp(rotor,(.103,.104,.102),.47,.44)
setp(gold,(.49,.235,.04),.36,.72)
setp(rubber,(.017,.0173,.0177),.68)
setp(bpy.data.materials['Caliper_Color'],(.59,.011,.005),.3,.29,.22)
setp(bpy.data.materials['Meshesalcnt0011_diff'],(.034,.031,.03),.52)
