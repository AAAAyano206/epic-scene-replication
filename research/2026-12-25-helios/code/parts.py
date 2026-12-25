"""World-space mechanical details. All parts are built once per scene, never per view."""
import bmesh
from math import atan2,hypot
def skin(label,points,faces,mat,ident):
    me=bpy.data.meshes.new(label);me.from_pydata(points,[],faces);me.update()
    ob=bpy.data.objects.new(label,me);sc.collection.objects.link(ob);ob.pass_index=ident
    me.materials.append(mat)
    for f in me.polygons:f.use_smooth=True
    return ob
def lathe(label,anchor,axis,side,profile,mat,ident,n=96,repeat=((0,0),)):
    vs=[];fs=[]
    for u,v in repeat:
        base=len(vs)
        for offset,rad in profile:
            for k in range(n):
                ang=k*2*pi/n;p=u+rad*cos(ang);q=v+rad*sin(ang)
                vs.append(tuple(a+b for a,b in zip(anchor,(p,side*offset,q) if axis=='y' else (side*offset,p,q))))
        for j in range(len(profile)-1):
            for k in range(n):
                a=base+j*n+k;b=base+j*n+(k+1)%n;fs.append((a,b,b+n,a+n))
    return skin(label,vs,fs,mat,ident)
def micro(m,freq,depth,power):
    ns=m.node_tree.nodes;link=m.node_tree.links.new
    coord=ns.new('ShaderNodeNewGeometry');noise=ns.new('ShaderNodeTexNoise')
    link(coord.outputs['Position'],noise.inputs[0]);noise.inputs['Scale'].default_value=freq
    bump=ns.new('ShaderNodeBump');bump.inputs['Strength'].default_value=power;bump.inputs['Distance'].default_value=depth
    link(noise.outputs[0],bump.inputs['Height']);link(bump.outputs[0],principled(m).inputs['Normal'])
def round_edges(o,cutoff):
    o.data=o.data.copy()
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00006)
    bm.normal_update();weights=bm.edges.layers.float.get('crease_edge') or bm.edges.layers.float.new('crease_edge')
    for e in bm.edges:
        e[weights]=1. if not e.is_manifold or e.calc_face_angle(0)>radians(cutoff) else 0.
    for f in bm.faces:f.smooth=True
    bm.to_mesh(o.data);bm.free()
    sub=o.modifiers.new(name='contour subdivision',type='SUBSURF');sub.levels=2;sub.render_levels=2
tint=material('Piston retainer',(.029,.029,.028),.42,.39,index=13)
ring=material('Machined metal',(.34,.337,.322),.27,.86,index=13)
cap=material('Wheel cap',(.005,.005,.006),.29,.46,.27,14)
gold=material('Warm alloy',(.7,.37,.037),.29,.72,.17,14)
rotor=material('Brake friction surface',(.168,.16,.148),.43,.48,index=12)
micro(rotor,750,.000103,.38)
recess=material('Blind hole interior',(.003,.003,.003),.86,index=15)
inox=material('Brushed steel',(.51,.47,.41),.21,.92,index=16)
bore=material('Heat discolored steel',(.069,.053,.042),.48,.64,index=17)
glyph=material('Badge polished',(.68,.69,.66),.19,.81,index=18)
rubber=material('Tyre shoulder rubber',(.013,.013,.013),.64,index=7)
micro(rubber,515,.00023,.58)
for o in meshes:
    if len(o.material_slots)==1 and o.material_slots[0].material.name=='Huracan_EVO_Paint' and len(o.data.polygons)>15:
        round_edges(o,29)
    if o.name in ('Object_255','Object_257002'):
        o.data=o.data.copy();o.data.materials.append(tint)
        for f in o.data.polygons:
            if o.material_slots[f.material_index].material.name=='Caliper_Color' and (o.matrix_world@f.center).x<-1.46:f.material_index=len(o.data.materials)-1
    if o.name in ('Object_255001','Object_257','Object_259001','Object_261'):
        round_edges(o,42)
        for slot in o.material_slots:
            if 'tyremichelin' in slot.material.name:slot.material=rubber
    if o.name in ('Object_273','Object_277'):
        for slot in o.material_slots:
            t=slot.material.node_tree;ns=t.nodes;link=t.links.new
            fr=next(n for n in ns if n.type=='FRESNEL');mix=next(n for n in ns if n.type=='MIX_SHADER')
            tr=next(n for n in ns if n.type=='BSDF_TRANSPARENT')
            tr.inputs[0].default_value=(.943,.967,.955,1)
            geom=ns.new('ShaderNodeNewGeometry');gain=ns.new('ShaderNodeMath');gain.operation='MULTIPLY'
            gain.inputs[1].default_value=.245;link(fr.outputs[0],gain.inputs[0]);link(gain.outputs[0],mix.inputs[0])
    if o.name=='Object_245':
        # Keep the original mesh, split the material ID for the physical steering rim only.
        for slot in o.material_slots:
            if slot.material.name=='Meshesalcnt0011_diff':
                slot.material.pass_index=21;setp(slot.material,(.043,.042,.04),.57)
paint=bpy.data.materials['Huracan_EVO_Paint'];setp(paint,(.002,.0022,.0026),.17,.69,.44)
micro(paint,231,.000012,.085)
for m in bpy.data.materials:
    if m.name.startswith('Meshesleatherdark2') or m.name.startswith('Meshesleatherwht'):
        setp(m,(.054,.048,.045),.49);micro(m,412,.00019,.46)
    if m.name=='Chrome_0':setp(m,(.26,.258,.25),.265,.84)
    if m.name=='Gloss_Black':setp(m,(.013,.014,.015),.27,.37)
for side in [-1,1]:
    # Approximate centerline of the original polygonal tips. Hollow profiles include inner walls.
    anchor=(-2.17,side*.351,.5245)
    lathe('Exhaust rolled rim',anchor,'x',-1,[(-.047,.063),(.028,.066),(.046,.066),(.048,.064),(.048,.059),(.046,.057),(.03,.057)],inox,81)
    lathe('Sleeve',anchor,'x',-1,[(.031,.057),(.024,.056),(.012,.055),(-.068,.054)],bore,81)
    lathe('Collector',anchor,'x',-1,[(-.059,.054),(-.06,.00001)],recess,81)
    for front in [True,False]:
        x,z,h,d,face,rad=(1.1792,.340,.947 if side<0 else .9535,.877 if side<0 else .8835,.198,.340) if front else (-1.4535,.357,.937 if side<0 else .9385,.887 if side<0 else .8885,.208,.357)
        anchor=(x,0,z);label=('Front' if front else 'Rear')+(' L' if side>0 else ' R')
        ident=71+int(front)*2+int(side>0)
        def spin(which,profile,mat,n=96,rep=((0,0),)):
            return lathe(label+' '+which,anchor,'y',side,profile,mat,ident,n,rep)
        spin('disc',[(d-.005,face),(d+.0008,face),(d+.0013,face-.004),(d+.0014,.091),(d+.001,.084)],rotor)
        spin('disc hat',[(d+.001,.092),(d+.009,.088),(d+.009,.078),(d+.008,.041)],tint)
        for num,j,sz in [(18,.081,.0038),(5,.054,.009)]:
            rep=[(j*cos(2*pi*k/num+pi/2),j*sin(2*pi*k/num+pi/2)) for k in range(num)]
            offset=h-.001 if num==5 else d+.009
            spin('bolt',[(offset-.002,sz),(offset+.003,sz),(offset+.005,sz*.81),(offset+.005,sz*.05)],ring,6,rep)
        # Dark inset drill mouths, not through-bores.
        holes=[((face-.014-j*.016)*cos(2*pi*k/26+j*.051),(face-.014-j*.016)*sin(2*pi*k/26+j*.051)) for k in range(26) for j in range(5)]
        spin('drill mouths',[(d+.0016,.0031),(d+.0018,.0026),(d+.0018,.0001)],recess,10,holes)
        spin('boss',[(h-.007,.034),(h+.003,.032),(h+.004,.029),(h+.004,.0001)],cap)
        spin('fine gold bevel',[(h+.004,.028),(h+.0046,.027),(h+.004,.026)],gold)
        v=[(x+u,side*(h+.0046),z+v) for u,v in [(-.017,.013),(0,.016),(.017,.013),(.013,-.006),(0,-.02),(-.013,-.006)]]
        skin('Center shield',v,[tuple(range(6))],gold,ident)
        for r in [rad-.038,rad-.031]:
            spin('sidewall bead',[(h-.009,r-.0018),(h-.005,r-.0008),(h-.005,r+.0008),(h-.009,r+.0018)],rubber)
