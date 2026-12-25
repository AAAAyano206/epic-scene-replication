"""Audit camera positions and separate the transmission experiment from material changes."""
def configure33(idx):
    if group33!='audit':return
    table=[
     ((3.12,.31,1.405),(.0,.0,.79),65),
     ((.57,2.15,1.26),(-.28,.18,.78),48),
     ((.75,.18,1.04),(-.40,.24,.74),25),
     ((1.43,2.07,.36),(1.30,.86,.30),29),
     ((-1.10,-.36,-3.87),(-.15,0,.22),28),
     ((-3.81,-.32,.36),(-1.96,0,.37),48)]
    loc,aim,mm=table[idx-1]
    cam.location=loc;cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
    camd.lens=mm;camd.dof.use_dof=False
    if idx==5:
        floor.hide_render=True;shell.hide_render=True
    if idx==3:
        bpy.data.objects['Object_277'].hide_render=True
    (dest/'diagnostic.json').write_text(json.dumps(dict(eye=loc,point=aim,lens=mm,floor_removed=idx==5,windshield_removed=idx==3)))
def audit33():
    rec=[]
    for ob in sc.objects:
        if ob.type!='MESH' or ob.hide_render:continue
        v=[ob.matrix_world@Vector(q) for q in ob.bound_box]
        rec.append(dict(name=ob.name,materials=[s.material.name if s.material else None for s in ob.material_slots],triangles=sum(len(p.vertices)-2 for p in ob.data.polygons),lo=[round(min(p[i] for p in v),5) for i in range(3)],hi=[round(max(p[i] for p in v),5) for i in range(3)]))
    (dest/'assets.json').write_text(json.dumps(rec,indent=1))
if group33=='audit':audit33()
sc.render.use_compositing=False
sc.use_nodes=False
if group33 not in ('r33','audit','rawday','rawcity','auditlit'):
    cfg=json.loads((root33.parent/'log/turntable.json').read_text())
    sh33=principled(paint)
    sh33.inputs['Coat Weight'].default_value=min(.96,max(.45,cfg['specular_scale']))
    sh33.inputs['Coat Roughness'].default_value=max(.04,min(.23,cfg['roughness']))
    sh33.inputs['Coat IOR'].default_value=1.51
    # Relighting is relative. A negative fitted intercept cannot be an albedo.
    sh33.inputs['Base Color'].default_value=(.0055,.0059,.0062,1)
    sh33.inputs['Metallic'].default_value=.105
    (dest/'coat-study.json').write_text(json.dumps({'strength':float(sh33.inputs['Coat Weight'].default_value),'roughness':float(sh33.inputs['Coat Roughness'].default_value),'black':'bounded prior','field':'camera-relative'}))
if group33=='auditlit':
    # Temporary lift bay setup, no geometry added to the vehicle.
    floor.hide_render=True;shell.hide_render=True
    def configure33(idx):
        centers={5:((0,0,-5.1),(0.,0.,.1),35),6:((-3.87,-.17,.39),(-1.98,0,.37),48)}
        loc,aim,mm=centers[idx];cam.location=loc
        cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
        if idx==5:cam.rotation_euler=(math.pi,0,0)
        camd.lens=mm;camd.dof.use_dof=False
        for lx,ly,lz,energy in [(-1.6,-.8,-2.23,230),(1.2,.41,-1.97,220),(-3.4,1.6,.8,135)]:
            bpy.ops.object.light_add(type='AREA',location=(lx,ly,lz))
            l=bpy.context.object;l.data.energy=energy;l.data.shape='DISK';l.data.size=2.35
            l.rotation_euler=(Vector((lx*.54,0.,.1))-l.location).to_track_quat('-Z','Y').to_euler()
        (dest/'diagnostic.json').write_text(json.dumps(dict(eye=loc,point=aim,lens=mm,floor_removed=True,work_lights=3)))
if group33 in ('pane','salon','r35','r36','warm','haze','hold','check','low','clear','axle','cabin','loadtest','r36b','polar'):
    from glass33 import install
    data33={}
    for obj,pane33 in [('Object_273','side'),('Object_277','front')]:
        m33=bpy.data.objects[obj].material_slots[0].material
        data33[obj]=install(m33,pane33,transmission=.928 if pane33=='front' else .903,roughness=.0125)
    sc.cycles.transparent_max_bounces=18
    sc.cycles.max_bounces=9
    (dest/'pane-fit.json').write_text(json.dumps(data33,indent=1))
    if group33!='pane':
        exec(compile((root33/'upholstery.py').read_text(),'upholstery.py','exec'))
if group33 in ('r35','polar','r36','r36b','hold','low','cabin','check','loadtest','clear'):
    # The filter angle is fixed for the full series. A scalar reflection attenuation
    # approximates a polarizer; this is not a Stokes/Mueller light transport simulation.
    for obj,gain33 in [('Object_273',.235),('Object_277',.082)]:
        m33=bpy.data.objects[obj].material_slots[0].material
        m33.node_tree.nodes['Glass33 Single Reflection'].inputs['Color'].default_value=(gain33,gain33,gain33,1.)
    if group33!='polar':
        if (group33=='low' and a.views[0] in ('4','5',4,5)) or batch33=='initial':
            from runpy import run_path
            build=run_path(str(root33/'initial-tray.py'))['build']
        else:
            from undertray import build
        ut33=build()
        (dest/'tray.json').write_text(json.dumps(ut33,indent=1,default=str))
        print('TRAY',str(ut33)[:175],flush=True)
        if not ut33['ok']:raise ValueError(ut33.get('error'))
        for k in ['tyre-wall','shoulder-contact']:
            mat=bpy.data.materials.get(k)
            if not mat:continue
            tree=mat.node_tree;shader=principled(mat)
            socket=shader.inputs['Base Color']
            if socket.is_linked:
                src=socket.links[0].from_socket
                scale=tree.nodes.new('ShaderNodeVectorMath');scale.operation='SCALE';scale.inputs['Scale'].default_value=1.34
                tree.links.new(src,scale.inputs[0]);tree.links.new(scale.outputs[0],socket)
if group33 in ('low','cabin','check'):
    def configure33(idx):
        table=[((3.12,.31,1.405),(.0,0,.79),65),((.57,2.15,1.26),(-.28,.18,.78),48),((-.74,-.20,1.035),(.49,.35,.63),25),((1.43,2.07,.36),(1.30,.86,.30),29),((0,0,-5.1),(0.,0.,.1),35),((-3.87,-.17,.39),(-1.98,0,.37),48)]
        loc,aim,mm=table[idx-1];cam.location=loc;cam.rotation_euler=(Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
        camd.lens=mm;camd.dof.use_dof=False
        if idx==5:cam.rotation_euler=(math.pi,0,0)
        if idx in [5,6]:
            floor.hide_render=True;shell.hide_render=True
            for lx,ly,lz,energy in [(-1.6,-.8,-2.23,230),(1.2,.41,-1.97,220),(-3.4,1.6,.8,135)]:
                bpy.ops.object.light_add(type='AREA',location=(lx,ly,lz))
                l=bpy.context.object;l.data.energy=energy;l.data.shape='DISK';l.data.size=2.35
                l.rotation_euler=(Vector((lx*.54,0.,.1))-l.location).to_track_quat('-Z','Y').to_euler()
        (dest/'diagnostic.json').write_text(json.dumps(dict(eye=loc,point=aim,lens=mm,floor_removed=idx>=5)))
if group33 in ('clear','r36','r36b','hold','cabin','loadtest','warm','haze'):
    # The exporter uses reversed triangles in the single sheet front windshield.
    # Use the angle to the near side for either winding. Do not evaluate a ray as inside solid glass.
    from mathutils import Vector
    def sheet33(ob,scale33):
        mat=ob.material_slots[0].material
        t=mat.node_tree;ns=t.nodes
        g=ns.new('ShaderNodeNewGeometry')
        dot=ns.new('ShaderNodeVectorMath');dot.operation='DOT_PRODUCT'
        t.links.new(g.outputs['Normal'],dot.inputs[0]);t.links.new(g.outputs['Incoming'],dot.inputs[1])
        def calc(op,x,y=None):
            n=ns.new('ShaderNodeMath');n.operation=op
            for j,val in enumerate((x,y)):
                if val is None:continue
                if isinstance(val,(float,int)):n.inputs[j].default_value=val
                else:t.links.new(val,n.inputs[j])
            return n.outputs[0]
        c=calc('ABSOLUTE',dot.outputs['Value'])
        F=calc('ADD',.04,calc('MULTIPLY',.96,calc('POWER',calc('SUBTRACT',1.,c),5.)))
        t.links.new(F,ns['Glass33 Reflection Gate'].inputs[0])
        ns['Glass33 Single Reflection'].inputs['Color'].default_value=(scale33,scale33,scale33,1)
        normal_counts=[0,0]
        for face in ob.data.polygons:
            normal=(ob.matrix_world.to_3x3().inverted().transposed()@face.normal).normalized()
            normal_counts[int(normal.z>0)]+=1
        return [ob.name,normal_counts,scale33]
    fitted33=[sheet33(bpy.data.objects['Object_277'],.178),sheet33(bpy.data.objects['Object_273'],.39)]
    (dest/'thin-window.json').write_text(json.dumps(fitted33))
if os.environ.get('STILL_DEVICE')=='CPU':
    sc.cycles.device='CPU'
if group33=='r36b':
    exec(compile((root33/'response.py').read_text(),'response.py','exec'))
if batch33 in ('r36c','r36d','r36e','r36f','r36g','r36h','r36i','r36j'):
    exec(compile((root33/'normals.py').read_text(),'normals.py','exec'))
if batch33 in ('r36d','r36e','r36f','r36g','r36h','r36i','r36j'):
    exec(compile((root33/'laminate.py').read_text(),'laminate.py','exec'))
if batch33 in ('r36e','r36f','r36g'):
    # Ray tests through the glass strike this trim. Give both sides a matte liner.
    mat=bpy.data.materials['Meshessuedeblack1_diff']
    sh=principled(mat)
    previous={}
    for key,val in [('Base Color',(.010,.0095,.009,1.)),('Metallic',0.),('Specular IOR Level',.14),('Roughness',.815),('Coat Weight',0.),('Sheen Weight',.09),('Emission Strength',0.)]:
        socket=sh.inputs[key]
        previous[key]=[list(socket.default_value) if key=='Base Color' else socket.default_value,[lk.from_node.name for lk in socket.links]]
        for lk in list(socket.links):mat.node_tree.links.remove(lk)
        socket.default_value=val
    (dest/'liner.json').write_text(json.dumps(previous,indent=1))
if batch33 in ('r36f','r36g'):
    exec(compile((root33/'quarter.py').read_text(),'quarter.py','exec'))
if batch33 in ('r36i','r36j'):
    exec(compile((root33/'street.py').read_text(),'street.py','exec'))
