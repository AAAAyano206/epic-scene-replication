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
