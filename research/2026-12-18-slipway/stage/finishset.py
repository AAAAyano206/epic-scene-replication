"""The same surface response through the full move. No screen-space vehicle replacement."""
from pathlib import Path
import os,math
import bpy,numpy as np
from stage import load
from mathutils import Vector
PI=math.pi
def tex(m,filename,offset,span):
    n=m.node_tree.nodes; L=m.node_tree.links.new
    img=n.new('ShaderNodeTexImage');img.image=bpy.data.images.load(str(Path(os.environ['T'])/'light'/filename),check_existing=True)
    img.projection='BOX';img.projection_blend=.24
    coord=n.new('ShaderNodeTexCoord');mapping=n.new('ShaderNodeMapping')
    mapping.inputs['Location'].default_value=offset;mapping.inputs['Scale'].default_value=span
    L(coord.outputs['Generated'],mapping.inputs['Vector']);L(mapping.outputs['Vector'],img.inputs[0])
    return img.outputs[0]
def finishes():
    for m in list(bpy.data.materials):
        if not m.use_nodes:continue
        n=m.node_tree.nodes;L=m.node_tree.links.new;x=n.get('Principled BSDF')
        if x is None:continue
        if m.name in ('Gunmetal casting','Abrasive surface','Cold pressed rim','Hardened edge'):
            patch=tex(m,'curve.png',(.026,.322,.322),(.101,.189,.189))
            b=n.new('ShaderNodeMixRGB');b.blend_type='MIX';b.inputs[0].default_value=.095
            base=x.inputs['Base Color']
            if base.is_linked:L(base.links[0].from_socket,b.inputs[1])
            else:b.inputs[1].default_value=base.default_value
            L(patch,b.inputs[2]);L(b.outputs[0],base)
            rough=n.new('ShaderNodeMapRange')
            for j,k in enumerate([.014,.11,.5,.245],1):rough.inputs[j].default_value=k
            L(patch,rough.inputs[0]);L(rough.outputs[0],x.inputs['Roughness'])
            x.inputs['Metallic'].default_value=.6
        if '.paint' in m.name:
            base=x.inputs['Base Color']; c=base.default_value
            if c[0]>.48 and c[1]<.48:base.default_value=(.81,.394,.012,1)
            if c[0]<.05 and c[2]>.24:base.default_value=(.006,.063,.363,1)
            x.inputs['Coat Weight'].default_value=.94;x.inputs['Coat Roughness'].default_value=.076
            x.inputs['Metallic'].default_value=.52
            dirt=n.new('ShaderNodeTexNoise')
            uv=n.new('ShaderNodeTexCoord');L(uv.outputs['Generated'],dirt.inputs['Vector'])
            dirt.inputs['Scale'].default_value=96.;dirt.inputs['Detail'].default_value=2.5
            r=n.new('ShaderNodeMapRange')
            for i,v in enumerate([.32,.82,.157,.31],1):r.inputs[i].default_value=v
            L(dirt.outputs[0],r.inputs[0]);L(r.outputs[0],x.inputs['Roughness'])
        if 'glass' in m.name.lower() and ('automotive' in m.name or 'window' in m.name):
            x.inputs['Roughness'].default_value=.076
            if "automotive" in m.name:x.inputs["Alpha"].default_value=.73
        if m.name.startswith('Port / ') and m.name.split(' / ')[1] in ('bank','rooms','atrium','tower','market','foundry'):
            x.inputs['Emission Strength'].default_value*=.49
            x.inputs['Coat Weight'].default_value=.54
            x.inputs['Coat Roughness'].default_value=.164
            x.inputs['Metallic'].default_value=.26
    # Skylines on reflecting surfaces use the upper strip of the generated establishing plate.
    for j,(q,w,y) in enumerate([(320,0,573),(360,1,573),(320,0,628),(360,1,628)]):
        m=load.steel('Upper-storey reflected glass '+str(j),(.32,.41,.44),.43,.26)
        n=m.node_tree.nodes;L=m.node_tree.links.new;x=n.get('Principled BSDF')
        patch=tex(m,'pivot.png',(.03,.788,.788),(.87,.193,.193))
        L(patch,x.inputs['Base Color']);L(patch,x.inputs['Emission Color'])
        x.inputs['Emission Strength'].default_value=2.65
        o=load.shape('Reflection strip',(q+(2 if w==0 else -2),y,13.6),(.025,54,16),m,None)
        o.visible_camera=False;o.visible_shadow=False;o.visible_diffuse=False;o.visible_transmission=False
def engine(car,idx):
    """Rigid hardware behind the moving bonnet plus compressible front modules."""
    iron=load.steel('Cast dark alloy',(.068,.075,.073),.43,.62,True)
    alu=load.steel('Machined alloy',(.32,.31,.284),.34,.78,True)
    trim=load.steel('Manifold plastic',(.012,.014,.018),.55,.05)
    heat=load.steel('Manifold oxide',(.24,.122,.044),.42,.62,True)
    yellow=load.steel('Sight cap',(.7,.346,.015),.41,.37)
    parent=load.link('Engine mounting '+str(idx),root=car.motion)
    def plate(loc,dim,m,bevel=.01):
        return load.shape('Bay '+str(idx),loc,dim,m,parent,bevel)
    plate((0,1.515,.447),(.91,.79,.397),iron,.052)
    plate((0,1.53,.713),(.605,.55,.154),trim,.036)
    plate((0,1.53,.78),(.199,.5,.043),alu,.014)
    plate((-.51,1.12,.65),(.256,.28,.226),trim,.022)
    for j in range(6):
        plate((0,1.31+j*.078,.806),(.18,.026,.014),iron,.006)
    for side in (-1,1):
        plate((side*.533,1.53,.425),(.088,1.17,.141),alu)
        plate((side*.63,1.55,.613),(.116,.928,.11),iron)
        for j in range(4):
            y=1.23+j*.135
            load.tube('Header',[(side*.274,y,.723),(side*.341,y,.696),(side*.374,y,.57),(side*.376,1.12,.448)],.026,heat,parent)
        for k in range(3):
            load.tube('Harness',[(side*(.31+k*.03),1.08,.59),(side*.445,1.186,.688+k*.017),(side*.436,1.628,.6),(side*.528,1.79,.43)],.011,trim,parent)
        load.shape('Mount',(side*.573,1.416,.712),(.088,0.,.03),alu,parent,.004,28)
        load.shape('Nut',(side*.573,1.416,.74),(.032,0.,.033),iron,parent,.003,8)
    load.shape('Cap',(.167,1.339,.802),(.046,0.,.022),yellow,parent,.004,24)
    front=load.link('Radiator support '+str(idx),root=car.motion,pos=(0,1.986,.536))
    load.shape('Fins',(0,0,0),(1.1,.085,.372),iron,front,.012)
    for i in range(13):
        load.shape('Rib',(0,.043,i*.027-.16),(.978,.012,.009),alu,front)
    for x in (-.25,.25):
        load.shape('Fan shroud',(x,-.058,0),(.162,0,.05),trim,front,.012,32,(PI/2,0,0))
    return front,parent
def dress(cars,vault,scene,state,frames,track):
    finishes()
    for i in (0,1):nose(cars[i])
    r,m=engine(cars[12],12)
    from json import loads
    ev=loads((Path(os.environ['ROOTPACK'])/'physics/events.json').read_text())
    if isinstance(ev,dict):ev=ev['events']
    stamp=next(e['t'] for e in ev if 'police9' in (e['a'],e['b']) and 'vault' in (e['a'],e['b']))
    a=np.clip((frames/120-stamp)/.093,0,1);a=a*(2-a)
    track(r,'location',np.array(r.location)+a[:,None]*[.075,-.22,-.105],frames)
    track(r,'rotation_euler',a[:,None]*[-.53,-.134,.25],frames)
    track(m,'location',a[:,None]*[.051,-.105,-.035],frames)
    track(m,'rotation_euler',a[:,None]*[-.085,-.021,.11],frames)
    for id in (11,12):
        car=cars[id]
        for side in (-1,1):
            root=car.motion
            black=load.steel('Inner sill',(.039,.045,.05),.46,.37)
            load.shape('Rocker',(side*.754,-.09,.297),(.084,2.34,.095),black,root,.026)
    print('FINISHSET',stamp,flush=True)
def move(index):
    pass

def nose(car):
    p=car.motion
    for o in p.children:
        if ".drl-" in o.name:o.hide_render=True
    dark=load.steel('Wet radiator shadow',(.006,.009,.012),.48,.35)
    alloy=load.steel('Anodised grille',(.121,.131,.143),.286,.78)
    zinc=load.steel('Alloy lip',(.41,.39,.33),.233,.89)
    black=load.steel('Air intake',(.009,.012,.016),.36,.28)
    drl=load.steel('Light pipe',(.85,.94,1.),.14,.29,False,8.2)
    amber=load.steel('Marker',(.98,.268,.018),.25,.46,False,3.)
    def box(a,b,c,r=.007):
        return load.shape('Radiator',a,b,c,p,r)
    box((0,2.906,.975),(1.08,.07,.413),dark,.047)
    for i in range(-15,16):
        box((i*.031,2.947,.98),(.009,.014,.34),alloy,.003)
    for i in range(-2,3):
        box((0,2.959,.978+i*.075),(.997,.033,.02),alloy,.005)
    box((0,2.968,.977),(.244,.036,.093),black,.024)
    for k in range(3):box(((k-1)*.05,2.989,.976),(.033,.013,.052),zinc,.004).rotation_euler[1]=.32
    box((0,2.837,.594),(1.61,.1,.158),black,.019)
    for i in (-1,0,1):box((0,2.895,.591+i*.043),(.84,.027,.014),alloy,.003)
    for sign in [-1,1]:
        box((.672*sign,2.708,1.019),(.333,.369,.212),dark,.031)
        box((.677*sign,2.894,1.015),(.29,.03,.153),alloy,.012)
        for dx in (-.058,.058):
            load.shape('Projector',(.673*sign+dx,2.923,1.012),(.045,0,.021),drl,p,.004,24,(PI/2,0,0))
        box((.675*sign,2.919,1.092),(.282,.032,.014),drl)
        box((.808*sign,2.91,1.053),(.017,.016,.087),drl)
        box((.815*sign,2.907,.987),(.021,.021,.043),amber)
        box((.635*sign,2.892,.593),(.196,.042,.056),alloy)
        box((.635*sign,2.916,.593),(.129,.022,.016),drl)
        box((.526*sign,2.953,.982),(.028,.05,.402),alloy)
        box((.081*sign,2.78,1.21),(.054,.017,.017),black)
    box((0,2.938,1.182),(1.08,.028,.024),zinc)
    box((0,2.934,.776),(1.08,.028,.03),alloy)
