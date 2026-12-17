"""Full-size frangible scenery anchored to the avenue."""
from pathlib import Path
import json, math
import bpy,bmesh,numpy as np
from stage import load
D=Path(__file__).parent

def palette():
    m={}
    for key,col in {
        'tyre':(.024,.021,.014),'steel':(.22,.253,.244),'vermilion':(.89,.091,.008),
        'ivory':(.87,.89,.86),'lime':(.265,.39,.013),'pumpkin':(.86,.208,.004),
        'rust':(.179,.063,.016),'pine':(.461,.224,.066),'ocean':(.005,.149,.24),
        'window':(.047,.192,.18),'red':(.7,.016,.008),'amber':(.98,.46,.025),
        'granite':(.325,.30,.228),'gold':(.962,.54,.02)
    }.items():
        m[key]=load.steel('Barricade / '+key,col,.29 if key in ('steel','ocean') else .49,
                 .69 if key=='steel' else .13,key in ('pine','rust','granite'),6.8 if key in ('red','amber') else .10 if key=='ivory' else 0)
    b=m['window'].node_tree.nodes.get('Principled BSDF')
    b.inputs['Roughness'].default_value=.097
    b.inputs['Transmission Weight'].default_value=.81
    b.inputs['Metallic'].default_value=.14
    return m
def sphere(mat,r,parent):
    mesh=bpy.data.meshes.new('Citrus');bm=bmesh.new()
    bmesh.ops.create_icosphere(bm,subdivisions=2,radius=r);bm.to_mesh(mesh);bm.free()
    mesh.materials.append(mat)
    for f in mesh.polygons:f.use_smooth=True
    return load.link('Citrus',mesh,parent)

def fixture(b,m):
    kind=b['kind'];root=load.link('FX / '+kind)
    col=m[b['paint']];dx,dy,dz=b['dim']
    def box(p,d,mat=col,bevel=.009,angle=0):
        return load.shape(kind,p,d,mat,root,bevel,rot=(0,angle,0))
    if kind=='ball':sphere(col,dx/2,root)
    elif kind=='lamp':
        load.shape('Lamp',(0,0,.004),(dx*.454,0,dz*.83),col,root,.016,20)
        load.shape('Lamp foot',(0,0,-dz*.43),(dx*.50,0,dz*.14),m['tyre'],root,.004,20)
    elif kind=='drum':
        for z,h,sz,mat in [(-.435,.097,.35,'tyre'),(-.085,.66,.304,'vermilion'),(.35,.256,.278,'vermilion'),(.147,.139,.309,'ivory'),(-.154,.135,.31,'ivory'),(.34,.112,.28,'ivory'),(.458,.044,.289,'vermilion')]:
            load.shape('Drum',(0,0,z),(sz,0,h),m[mat],root,.009,20)
    elif kind=='board':
        box((0,0,0),(dx,dy,dz),col,.011)
        count=6
        for i in range(count):
            x=(i-2.5)*(dx-.26)/(count-1)
            box((x,-dy*.51-.002,0),(.117,.005,dz*.879),m['ivory'],.001,-.448 if i<3 else .448)
        box((0,dy*.51,0),(dx*.94,.018,.072),m['steel'])
    elif kind=='crate':
        box((0,0,-.02),(dx-.043,dy-.047,dz-.082),col)
        for side in [-1,1]:
            for h in [-.15,.15]:box((0,side*(dy-.022)/2,h),(dx,.022,.061),m['pine'])
            box((side*(dx-.032)/2,0,.135),(.032,dy-.012,.111),m['pine'])
    elif kind=='krail':
        box((0,0,-.296),(dx,dy,.294),col,.045)
        box((0,0,.128),(dx*.54,dy-.044,.616),col,.045)
        for s in [-1,1]:
            box((s*.21,0,.13),(.008,dy*.88,.091),m['ivory' if b['paint']=='vermilion' else 'vermilion'],.002)
            for y in [-.71,.71]:
                box((s*.21,y,.127),(.032,.115,.486),col)
    elif kind=='pane':
        box((0,0,0),(.016,dy,dz) if dx<.06 else (dx,.016,dz),col,.002)
    else:
        box((0,0,0),(dx,dy,dz),col,min(.013,min(dx,dy,dz)*.12))
        if kind=='flute':
            for s in [-1,1]:
                box((s*dx*.509 if dx<.1 else 0,s*dy*.509 if dy<.1 else 0,-.071),
                    (.015,dy,.023) if dx<.1 else (dx,.015,.023),col,.003)
        if kind=='post':
            for h in (-.79,.34,.907):box((0,0,h),(dx+.008,dy+.008,.126),m['gold'])
    return root

def build(track,frames,step):
    m=palette()
    parts=json.loads((D/'parts.json').read_text());pack=np.load(D/'debris.npz')
    begin,end_time=frames.min()*step/120,frames.max()*step/120
    for tag,group in parts.items():
        if end_time<group['start']/120-16 or begin>group['start']/120+16:continue
        paths=pack[tag];start=group['start'];end=start+len(paths)-1
        use=frames[(frames*step>=start-step)&(frames*step<=end+step)]
        if len(use)<=1:use=frames[[0,-1]]
        indices=np.clip(use*step-start,0,len(paths)-1)
        for i,b in enumerate(group['items']):
            ob=fixture(b,m);ob.rotation_mode='QUATERNION'
            path=paths[indices,i];q=path[:,3:].copy()
            flips=np.sum(q[:-1]*q[1:],axis=1)<0
            q[1:]*=np.cumprod(np.where(flips,-1,1))[:,None]
            track(ob,'location',path[:,:3],use);track(ob,'rotation_quaternion',q,use)
    if end_time<27:return
    road=json.loads((D.parent/'physics'/'road.json').read_text())
    for o in road['static_collision_geometry']:
        if not o['name'].startswith('trip'):continue
        p=o['center'];dim=o['full_size'];a=o['euler_xyz']
        root=load.link('Road works',None,None,p);root.rotation_euler=a
        load.shape('Broken concrete lip',(0,0,0),dim,m['granite'],root,.034)
        for i in range(int(dim[1]//1.25)):
            y=-dim[1]/2+.59+i*1.25
            load.shape('Catseye',(0,y,dim[2]*.5+.004),(dim[0]*.89,.51,.01),m['gold'],root,.003)
        if a[0]!=0:
            # Kerb support under the inclined surface, exposed expansion joint and grating.
            for j in range(12):
                f=(j+.5)/12
                y=dim[1]*(f-.5);z=p[2]+math.sin(a[0])*y-dim[2]*.5
                if z>.006:
                    load.shape('Kerb footing',(p[0],p[1]+y,z*.46),(dim[0]*.94,dim[1]/12+.01,z*1.08),m['granite'],None,.006)
            for u in (-1,1):
                load.shape('Bent steel rail',(u*dim[0]*.5,0,.012),(.095,dim[1],dim[2]*.97),m['steel'],root,.01)
            for j in range(12):
                load.shape('Anti skid',(0,dim[1]*((j+.5)/12-.5),dim[2]*.5+.009),(dim[0]*.71,.052,.014),m['steel'],root,.003)
            for sign in (-1,1):
                load.shape('Edge',(sign*dim[0]*.47,0,dim[2]/2+.007),(.044,dim[1]-.02,.011),m['ivory'],root,.002)
    for side in [-1,1]:
        for i in range(105):
            y=1124+4.51*i
            x=side*(13.91+max((1150-y)*.096,0))
            load.shape('Road works',(x,y,.35),(.60,4.49,.70),m['granite'],None,.034)
            load.shape('Lane guide',(x-side*.301,y,.48),(.013,4.47,.109),m['gold'] if i%2 else m['ivory'],None,.002)
            if i%3==0:load.shape('Marker',(x,y,.79),(.072,0,.175),m['amber'],None,.01,12)
