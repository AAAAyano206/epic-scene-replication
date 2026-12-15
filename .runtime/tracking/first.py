"""Create the self-contained tracking test in Blender 4.5.3, metres, +X forward."""
import bpy, math, sys, os, json, time, random
import numpy as np
from pathlib import Path
from mathutils import Matrix, Vector
from math import pi, cos, sin, radians, exp, atan2, sqrt
P = Path(__file__).resolve().parent
sys.path.insert(0,str(P))
from dynamics import Sim
D = Path(os.environ.get('TRACK_ASSETS',P))
OUT = Path(os.environ.get('TRACK_OUT',P))
OUT.mkdir(exist_ok=True,parents=True)
random.seed(318)
sim=Sim(wheelbase=2.65,radius=.358)
N=480
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='CYCLES'
s.frame_start=1;s.frame_end=N;s.render.fps=120;s.render.fps_base=1
s.render.resolution_x=1920;s.render.resolution_y=960;s.render.resolution_percentage=100
s.render.use_motion_blur=True;s.render.motion_blur_shutter=.88
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=0.05
s.cycles.max_bounces=5;s.cycles.diffuse_bounces=2;s.cycles.glossy_bounces=3
s.cycles.transmission_bounces=4;s.cycles.sample_clamp_indirect=5
s.cycles.samples=32;s.cycles.use_denoising=True
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB'
s.render.image_settings.compression=12
s.render.use_persistent_data=True
def obj(name,data=None,loc=(0,0,0),parent=None):
    o=bpy.data.objects.new(name,data);s.collection.objects.link(o);o.parent=parent;o.location=loc
    return o
def geo(name,v,f,m,par=None,loc=(0,0,0),smooth=False):
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update();me.materials.append(m)
    o=obj(name,me,loc,par)
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    return o
def box(name,pos,dims,m,par=None,bev=0,rotz=0):
    a,b,c=[i*.5 for i in dims]
    v=[(x,y,z) for z in [-c,c] for x,y in [(-a,-b),(a,-b),(a,b),(-a,b)]]
    o=geo(name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,par,pos)
    o.rotation_euler.z=rotz
    if bev:
        be=o.modifiers.new('Machined edge','BEVEL');be.width=bev;be.segments=3;be.harden_normals=True
        o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
    return o
def val(nt,node,k,x):
    if isinstance(x,bpy.types.NodeSocket):nt.links.new(x,node.inputs[k])
    else:node.inputs[k].default_value=x
def nd(nt,kind,attrs=None,inputs=None):
    n=nt.nodes.new(kind)
    for k,v in (attrs or {}).items(): setattr(n,k,v)
    for k,v in (inputs or {}).items():val(nt,n,k,v)
    return n
def shader(m):
    return m.node_tree.nodes.get("Principled BSDF")
def mat(name,color,metal=0,rough=.3,coat=0,em=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    b=shader(m);b.inputs['Base Color'].default_value=(*color,1);b.inputs['Metallic'].default_value=metal
    b.inputs['Roughness'].default_value=rough;b.inputs['Coat Weight'].default_value=coat;b.inputs['Coat Roughness'].default_value=.085
    if em:b.inputs['Emission Color'].default_value=(*color,1);b.inputs['Emission Strength'].default_value=em
    return m
def mathn(nt,op,a,b):
    return nd(nt,'ShaderNodeMath',{'operation':op},{0:a,1:b}).outputs[0]
def vect(nt,op,a,b):
    return nd(nt,'ShaderNodeVectorMath',{'operation':op},{0:a,1:b}).outputs[0]
def tex(nt,p,scale,rough=.64,detail=3):
    return nd(nt,'ShaderNodeTexNoise',inputs={'Vector':p,'Scale':scale,'Roughness':rough,'Detail':detail}).outputs[0]
def uv0(nt):
    return nd(nt,'ShaderNodeTexCoord').outputs['Object']
def bump(m,h,strength,distance):
    nt=m.node_tree
    val(nt,shader(m),'Normal',nd(nt,'ShaderNodeBump',inputs={'Height':h,'Strength':strength,'Distance':distance}).outputs[0])
def ramp(nt,u,lo,hi,mn=.2,mx=.8):
    n=nd(nt,'ShaderNodeValToRGB',inputs={0:u})
    for e,c,x in zip(n.color_ramp.elements,[lo,hi],[mn,mx]):e.color=(*c,1);e.position=x
    return n.outputs[0]
def img(nt,name,coord,noncolor=False):
    im=bpy.data.images.load(str(D/name),check_existing=True)
    if noncolor:im.colorspace_settings.name='Non-Color'
    return nd(nt,'ShaderNodeTexImage',{'image':im},{'Vector':coord}).outputs[0]
def circ(n,r,y):return [(r*cos(2*pi*i/n),y,r*sin(2*pi*i/n)) for i in range(n)]
def lathe(name,profile,m,pa,n=144,loc=(0,0,0)):
    v=[];f=[]
    for j,(r,y) in enumerate(profile):
        v.extend(circ(n,r,y))
        if j:
            for i in range(n):
                a=(j-1)*n+i;b=(j-1)*n+(i+1)%n;f.append((a,a+n,b+n,b))
    return geo(name,v,f,m,pa,loc,True)
def disk(name,r,y,d,m,pa,loc=(0,0,0),n=96):
    return lathe(name,[(.0001,y-d/2),(r-.0006,y-d/2),(r,y-d/2+.0004),(r,y+d/2-.0004),(r-.0006,y+d/2),(.0001,y+d/2)],m,pa,n,loc)
def txt(name,letters,size,at,m,parent,theta=0,depth=.0002):
    data=bpy.data.curves.new(name,'FONT');data.body=letters;data.size=size;data.align_x='CENTER';data.align_y='CENTER'
    data.extrude=depth;data.bevel_depth=.00006;data.resolution_u=3;data.materials.append(m)
    o=obj(name,data,at,parent);o.rotation_euler=(Matrix.Rotation(-theta,4,'Y')@Matrix.Rotation(pi/2,4,'X')).to_euler()
    return o
paint=mat('Rosso • ceramic clear lacquer',(.46,.010,.0065),.48,.23,.96)
nt=paint.node_tree; b=shader(paint); b.inputs['Coat Roughness'].default_value=.063
u=uv0(nt);metallic=tex(nt,u,850,.5,2)
val(nt,b,'Base Color',ramp(nt,metallic,(.247,.0025,.0035),(.54,.013,.006)))
val(nt,b,'Coat Normal',nd(nt,'ShaderNodeBump',inputs={'Height':tex(nt,u,98),'Strength':.12,'Distance':.00012}).outputs[0])
rim=mat('Two tone • forged aluminum',(.35,.373,.39),.93,.255,.25)
silver=mat('Diamond turned faces',(.59,.62,.65),.93,.19,.22)
chrome=mat('Valve • chrome',(.56,.6,.62),.96,.14)
rotor=mat('Carbon ceramic rotor',(.157,.144,.127),.71,.46)
iron=mat('Forged graphite',(.069,.075,.084),.82,.32)
ink=mat('Deep cavities',(.003,.004,.005),.08,.57)
trim=mat('Dark trim',(.013,.014,.017),.35,.305)
plastic=mat('Grille • black satin',(.012,.013,.014),.05,.48)
glass=mat('Smoked laminated glazing',(.013,.022,.026),.28,.101,.62)
amber=mat('Saffron • monobloc caliper',(.97,.36,.017),.32,.32,.38)
cap=mat('Ceramic crest',(.85,.47,.016),.22,.24,.52)
leather=mat('Ebony leather',(.015,.010,.009),0,.57)
rub=mat('Tyre • vulcanised rubber',(.016,.016,.017),0,.55)
nt=rub.node_tree;u=uv0(nt)
val(nt,shader(rub),'Base Color',ramp(nt,tex(nt,u,32),(.0075,.0076,.008),(.027,.026,.025)))
bump(rub,tex(nt,u,970,.6,2),.28,.00024)
rub2=mat('Sidewall • raised type',(.038,.037,.035),0,.51)
lamp=mat('Running lights',(.86,.93,1),.55,.19,0,3)
tail=mat('Rear lamps',(.34,.002,.001),.3,.18,.82)
led=mat('Reflector housing',(.4,.45,.49),.95,.1,.5)
nt=rotor.node_tree;bump(rotor,tex(nt,uv0(nt),410),.16,.00015)
# Street surface has the identical continuous longitudinal profile as the half-car.
ground=mat('Asphalt • aggregate',(.08,.08,.08),.03,.57)
nt=ground.node_tree;u=uv0(nt);uv=vect(nt,'MULTIPLY',u,(.46,.46,.46))
alb=img(nt,'asphalt_02_diff.jpg',uv); disp=img(nt,'asphalt_02_disp.jpg',uv,True)
coarse=tex(nt,u,1.6,.63,5);fine=tex(nt,u,370,.62,2)
diff=vect(nt,'MULTIPLY',alb,ramp(nt,coarse,(.18,.20,.225),(.52,.55,.6)))
val(nt,shader(ground),'Base Color',diff)
val(nt,shader(ground),'Roughness',ramp(nt,coarse,(.27,)*3,(.72,)*3,.21,.73))
bump(ground,mathn(nt,'ADD',disp,mathn(nt,'MULTIPLY',fine,.28)),.54,.0025)
def ribbon(name,aa,bb,yy,w,m,h=0,dx=.02):
    v=[];f=[]
    for i,x in enumerate(np.linspace(aa,bb,max(2,math.ceil((bb-aa)/dx)+1))):
        z=sim.road(x)+h;v.extend([(x,yy-w*.5,z),(x,yy+w*.5,z)])
        if i:f.append((2*i-2,2*i,2*i+1,2*i-1))
    return geo(name,v,f,m,smooth=True)
road=ribbon('Street • measured contact surface',-40,80,0,19,ground)
white=mat('Porous lane paint',(.45,.43,.37),0,.61)
nt=white.node_tree;u=uv0(nt);v=tex(nt,u,105)
val(nt,shader(white),'Base Color',ramp(nt,v,(.053,.06,.065),(.58,.57,.5),.33,.53));bump(white,v,.5,.0012)
for i in range(-4,11):
    ribbon('Lane • white dash',i*4.5,i*4.5+1.38,-1.734,.103,white,.0006)
    ribbon('Lane • opposing',i*4.5,i*4.5+1.8,2.3,.096,white,.0006)
def link_ground(tire):
    group=bpy.data.node_groups.new(tire.name+' • tyre contact','GeometryNodeTree')
    group.interface.new_socket(name='Geometry',in_out='INPUT',socket_type='NodeSocketGeometry')
    group.interface.new_socket(name='Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    gp=nd(group,'NodeGroupInput');end=nd(group,'NodeGroupOutput')
    rot=nd(group,'GeometryNodeTransform',inputs={'Geometry':gp.outputs[0]})
    gnd=nd(group,'GeometryNodeObjectInfo',{'transform_space':'RELATIVE'},{'Object':road})
    pt=nd(group,'GeometryNodeInputPosition').outputs[0]
    pos=vect(group,'ADD',pt,(0,0,1))
    hit=nd(group,'GeometryNodeRaycast',inputs={'Target Geometry':gnd.outputs['Geometry'],'Source Position':pos,'Ray Direction':(0,0,-1),'Ray Length':3.0})
    delta=mathn(group,'SUBTRACT',1.00018,hit.outputs['Hit Distance'])
    lift=mathn(group,'MAXIMUM',delta,0.)
    y=nd(group,'ShaderNodeSeparateXYZ',inputs={0:pt}).outputs['Y']
    bulb=mathn(group,'MAXIMUM',0.,mathn(group,'ADD',delta,.043))
    thick=mathn(group,'MULTIPLY',mathn(group,'MULTIPLY',y,bulb),.85)
    offset=nd(group,'ShaderNodeCombineXYZ',inputs={1:thick,2:lift})
    final=nd(group,'GeometryNodeSetPosition',inputs={'Geometry':rot.outputs[0],'Offset':offset.outputs[0]})
    val(group,end,'Geometry',final.outputs[0])
    tire.modifiers.new('Follow road • loaded tyre','NODES').node_group=group
    return rot.inputs['Rotation']

# Use the imported coachwork and castings, replacing smooth tyres and brake assemblies.
body=obj('Suspended body')
hubs={};spins={};tires={};rots={}
for axle,a in [('F',1.325),('R',-1.325)]:
    for side,cy in [('R',-.827),('L',.827)]:
        tag=axle+side
        anchor=hubs[tag]=obj('Hub.'+tag,None,(a,cy,.344))
        spins[tag]=obj('Spin.'+tag,None,(0,0,0),anchor)
        half=.124 if axle=='F' else .136
        contour=[(.261,-half+.014),(.277,-half+.001),(.282,-half-.003),(.287,-half-.004),(.289,-half-.0025),(.293,-half-.004),(.31,-half-.008),(.323,-half-.0075),(.33,-half-.005),(.332,-half-.004),(.333,-half-.0048),(.337,-half-.0035),(.343,-half),(.351,-half+.008),(.355,-half+.017),(.357,-half+.025)]
        prof=contour[:]
        for g in [-.071,-.024,.024,.071]:
            prof.extend([(.358,g-.0065),(.3575,g-.005),(.352,g-.0038),(.351,g+.0035),(.3576,g+.005),(.358,g+.0065)])
        prof.extend([(r,-y) for r,y in reversed(contour)])
        prof.append(contour[0])
        t=tires[tag]=lathe('Casing.'+tag,prof,rub,anchor,384 if tag=='FR' else 176)
        # Shoulder sipes cut into the tread and run into the four drainage channels.
        for vi in t.data.vertices:
            x,y,z=vi.co;r=math.hypot(x,z)
            if r<.344:continue
            ang=atan2(x,z)
            q=((ang+abs(y)*.83)*68/(2*pi))%1
            if abs(y)>.079 and q<.235:vi.co*=1-.006*(1-abs(q-.115)/.12)
        t.data.update()
        rots[tag]=link_ground(t)
        if side=='R':
            spin=spins[tag]
            # Curved, flush cast-in legends. Slightly different gloss from the tyre.
            for center,msg,sz,spaces in [(-.42,'A  R  D  E  N',.023,.034),(2.60,'SPORT   •   R',.019,.042),
                                         (1.14,'245 / 35   ZR 20   95 Y',.0095,.022),(-2.11,'RADIAL    TUBELESS',.009,.022)]:
                for i,ch in enumerate(msg):
                    if ch==' ':continue
                    phi=center+(i-(len(msg)-1)/2)*spaces
                    txt('Emboss.'+tag,ch,sz,(.311*sin(phi),-half-.00815,.311*cos(phi)),rub2,spin,-phi,.00031)
            for r in [.297,.3255,.327]:
                y=-half-(.006 if r<.3 else .0071)
                lathe('Mould ring',[(r-.0004,y+.0003),(r,y-.0007),(r+.0004,y+.0003)],rub,spin,224)
            # Wheel marker is a physical nickel valve and amber inspection dot.
            phi=.23
            vx,vz=.255*sin(phi),.255*cos(phi)
            disk('Valve seat.'+tag,.0072,-half-.002,.014,ink,spin,(vx,0,vz),24)
            disk('Nickel valve.'+tag,.0047,-half-.012,.009,chrome,spin,(vx,0,vz),20)
            disk('Check.'+tag,.0044,-half-.0084,.0016,amber,spin,(.311*sin(phi),0,.311*cos(phi)),36)
            disk('Rotor.'+tag,.211,-.038,.021,rotor,spin)
            lathe('Rotor edge',[(.207,-.049),(.211,-.049),(.212,-.046),(.212,-.027)],iron,spin)
            disk('Hat',.11,-.058,.025,iron,spin)
            for i in range(24):
                for j,r in enumerate([.136,.158,.178,.198]):
                    if i%2==0 and j%2:continue
                    a=2*pi*i/24+j*.039
                    disk('Cross drilling',.004,-.0492,.0013,ink,spin,(r*sin(a),0,r*cos(a)),10)
            for j in range(7):
                r=.12+j*.013
                lathe('Concentric tooling marks',[(r,-.0488),(r+.00055,-.0488)],iron,spin)
            # Fixed opposed-piston caliper around the rear edge of the rotor.
            cal=obj('Caliper.'+tag,None,(-.176,-.061,.016),anchor);cal.rotation_euler.y=.085
            box('Bridge',(-.005,.012,0),(.091,.087,.188),amber,cal,.018)
            for j in [-1,1]:
                ob=box('Cast shoulder',(.011,.0,.082*j),(.081,.064,.086),amber,cal,.016)
                ob.rotation_euler.y=.47*j
                disk('Piston cap',.028,-.031,.013,amber,cal,(.001,0,.048*j),40)
                disk('Fastener',.005,-.036,.008,iron,cal,(-.026,0,.077*j),12)
            box('Face',(-.002,-.03,0),(.065,.019,.15),amber,cal,.009)
            txt('Brake script','R A C I N G',.018,(0,-.040,0),ink,cal,pi/2)
            disk('Crest.'+tag,.0345,-half+.006,.014,cap,spin)
            disk('Crest ring.'+tag,.0366,-half+.010,.01,iron,spin)
            txt('Monogram','A',.047,(0,-half-.002,0),ink,spin)
        else:disk('Rotor.'+tag,.211,.038,.021,rotor,spins[tag])
before=set(s.objects)
bpy.ops.import_scene.gltf(filepath=str(D/'car.glb'))
added=list(set(s.objects)-before)
added.sort(key=lambda ob:ob.name)
bb=Matrix.Rotation(-pi/2,4,'Z')
xform={o:o.matrix_world.copy() for o in added}
parts={'body':paint,'lights_red':tail,'plastic_gray':plastic,'metal':iron,'lights':led,'leds':lamp,
       'leather':leather,'glass':glass,'grills':ink,'chrome':chrome,'brakes':tail,'wipers':trim,
       'yellow_trim':cap,'interior_light':plastic,'interior_dark':trim,'trim':leather}
for o in added:
    if o.type!='MESH':continue
    name=o.name.split('.')[0];par=body
    mat0=parts.get(name,trim)
    m=Matrix.Translation((.170,0,-.358))@bb@xform[o]
    if name in ['tire','brake','centre','yellow_trim']:
        bpy.data.objects.remove(o,do_unlink=True);continue
    if name in ['wheel','nuts'] or name.startswith('rim_'):
        tag=o.parent.name.split('_')[-1].upper()
        par=spins[tag]
        origin=xform[o.parent].translation
        m=bb@Matrix.Translation(-origin)@xform[o]
        mat0=silver if name.startswith('rim_') else (iron if name=='nuts' else rim)
    me=o.data.copy()
    o.parent=par;o.matrix_parent_inverse=Matrix.Identity(4);o.matrix_basis=Matrix.Identity(4);o.data=me
    me.transform(m)
    if m.to_3x3().determinant()<0:me.flip_normals()
    me.materials.clear();me.materials.append(mat0)
    me.update()
for o in added:
    try:
        if o.type!='MESH':bpy.data.objects.remove(o,do_unlink=True)
    except ReferenceError:pass
# Fixed-world street and the objects reflected in the car's clear coat.
wall=mat('Old masonry',(.2,.135,.088),0,.68)
nt=wall.node_tree;u=uv0(nt)
uv=nd(nt,'ShaderNodeSeparateXYZ',inputs={0:u})
muv=nd(nt,'ShaderNodeCombineXYZ',inputs={0:uv.outputs[0],1:uv.outputs[2]}).outputs[0]
al=img(nt,'dark_brick_wall_diff.jpg',vect(nt,'MULTIPLY',muv,(.37,.37,.37)))
val(nt,shader(wall),'Base Color',al);bump(wall,al,.15,.008)
stone=mat('Weathered limestone',(.3,.26,.204),0,.77)
nt=stone.node_tree;u=uv0(nt);nv=tex(nt,u,4.0);bump(stone,nv,.42,.003)
val(nt,shader(stone),'Base Color',ramp(nt,nv,(.084,.074,.062),(.43,.39,.32)))
frame=mat('Industrial glazing frames',(.017,.023,.024),.6,.45)
window=mat('Panes of glass',(.026,.041,.053),.57,.12,.51)
lit=mat('Amber storefront',(.98,.48,.17),.05,.38,.1,2.8)
for side in [-1,1]:
    y=side*(8.4 if side==1 else 6.6)
    for k in range(-3,10):
        x=4.95*k
        if k in ((1,5) if side<0 else (3,7)):continue
        box('Warehouse', (x,y+side*2,5.5),(4.956,4,11),wall)
        box('Dado', (x,y-side*.08,.44),(4.95,.19,.88),stone)
        for z in [.85,4.35,8.2]:
            box('Cornice',(x,y-side*.13,z),(4.95,.295,.14),stone)
        box('Pilaster',(x+2.23,y-side*.19,4),(.4,.47,8),stone,bev=.024)
        for z in [2.47,6.28]:
            for a in [-1.12,.91]:
                x0=x+a
                box('Reveal',(x0,y-side*.04,z),(1.73,.16,2.96),frame)
                box('Window',(x0,y-side*.13,z),(1.57,.05,2.74),window if random.random()>.135 else lit)
                for q in [-.4,0,.4]:box('Mullion',(x0+q,y-side*.17,z),(.025,.06,2.75),frame)
                for q in [-.68,0,.68]:box('Transom',(x0,y-side*.17,z+q),(1.6,.055,.026),frame)
                box('Sill',(x0,y-side*.17,z-1.48),(1.94,.44,.15),stone)
    for i in range(-7,26):
        box('Kerb',(i*2.1,side*4.06,.035),(2.085,.2,.19),stone,bev=.013)
    box('Paving',(17,side*5.71,.04),(66,3.13,.15),stone)
    for j in range(-3,8):
        x=6*j+.45
        box('Cast-iron post',(x,side*4.49,2.9),(.10,.10,5.8),frame,bev=.03)
        box('Lamp',(x,side*4.49,5.64),(.18,.25,.43),lit,bev=.032)
world=s.world=bpy.data.worlds.new('Street • available daylight');world.use_nodes=True
nt=world.node_tree
texco=nd(nt,'ShaderNodeTexCoord')
v=nd(nt,'ShaderNodeMapping',inputs={'Vector':texco.outputs['Generated'],'Rotation':(0.,0.,.58)})
env=nd(nt,'ShaderNodeTexEnvironment',{'image':bpy.data.images.load(str(D/'london.hdr'))},{'Vector':v.outputs[0]})
bg=nt.nodes.get('Background')
val(nt,bg,'Color',env.outputs[0]);bg.inputs[1].default_value=1.05
def illum(name,typ,position,target,power,rgb,size):
    a=bpy.data.lights.new(name,typ);a.energy=power;a.color=rgb
    o=obj(name,a,position);o.rotation_euler=(Vector(target)-Vector(position)).to_track_quat('-Z','Y').to_euler()
    if typ=='SUN':a.angle=size
    if typ=='AREA':a.shape='RECTANGLE';a.size=size[0];a.size_y=size[1]
    return o
illum('Long afternoon','SUN',(9.1,-2.5,5.4),(0,0,0),3.0,(1,.79,.56),.105)
for j in range(5):
    illum('Skylight','AREA',(j*8-1,-4.7,4.15),(j*8,0,.4),330,(.93,.95,1.0),(6,2.3))
cam=obj('Low tracking camera',bpy.data.cameras.new('Anamorphic framing'))
s.camera=cam;cam.data.lens=46;cam.data.sensor_width=36;cam.data.clip_start=.02
focus=obj('Focus')
cam.data.dof.use_dof=True;cam.data.dof.focus_object=focus;cam.data.dof.aperture_fstop=4.3;cam.data.dof.aperture_blades=9
def key(o,field,f):
    o.keyframe_insert(data_path=field,frame=f)
def animate():
    for i in range(-1,N+2):
        t=i/120;f=i+1
        u=min(4,max(0,t));st=sim.at(u);x=st['x']+(t-u)*st['speed'];q=t/4
        body.location=(x,0,.344+st['heave']);body.rotation_euler=(0,-st['pitch'],0)
        key(body,'location',f);key(body,'rotation_euler',f)
        for tag,a in hubs.items():
            ax='front' if tag[0]=='F' else 'rear'
            a.location=(x+(1.325 if ax=='front' else -1.325),a.location.y,st[ax+'_z'])
            key(a,'location',f)
            theta=st[ax+'_angle']+(t-u)*st['speed']/.358+(.63 if ax=='front' else .14)
            spins[tag].rotation_euler.y=theta
            key(spins[tag],'rotation_euler',f)
            rot=rots[tag];rot.default_value=(0,theta,0);key(rot,'default_value',f)
        # Longitudinal drift across the hub, isolated vertical rig with subtle chassis vibration.
        sweep=1.44-2.21*q+.14*sin(2*pi*q)
        distance=3.15-.59*sin(pi*q)+.18*q
        z=.299+.08*q+.004*sin(8.7*t)+.0012*sin(30*t)+.00055*sin(47*t)
        cam.location=(x+1.325+sweep,-.96-distance,z)
        here=(x+1.325+.11*cos(pi*q),-.961,.448+.023*cos(2*pi*q)+.0009*sin(13*t))
        cam.rotation_euler=(Vector(here)-cam.location).to_track_quat('-Z','Y').to_euler()
        focus.location=(x+1.325,-.948,st['front_z'])
        key(cam,'location',f);key(cam,'rotation_euler',f);key(focus,'location',f)
    for ac in bpy.data.actions:
        for fc in ac.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
animate()
s.frame_set(1)
bpy.context.view_layer.update()
for o in s.objects:
    if o.parent==spins['FR'] and (o.name in ['wheel.003','rim_fr','nuts.003']):
        print('CASTING',o.name,[tuple(round(float(r),4) for r in q) for q in [o.bound_box[0],o.bound_box[6]]],flush=True)
s.render.filepath='//frames/'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'tracking.blend'),compress=True)
print('BUILT',len(s.objects),len(bpy.data.actions),flush=True)

