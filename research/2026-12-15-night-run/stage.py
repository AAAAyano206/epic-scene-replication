"""Extract local groups from the tracking rig. All exported poses are in metres."""
from pathlib import Path
import bpy, math, sys, os, json, struct
import numpy as np
from mathutils import Matrix, Vector
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import route
from math import pi, sin, cos
A=Path('.runtime/night-run/assets').resolve()
O=P/'outputs'
keys=['FR','FL','RR','RL']
bpy.ops.wm.open_mainfile(filepath=str(P.parent/'2026-12-15-tracking'/'outputs'/'tracking.blend'))
s=bpy.context.scene
B=s.objects['Suspended body']
H={k:s.objects['Hub.'+k] for k in keys}
S={k:s.objects['Spin.'+k] for k in keys}
keep=set([B,*H.values()])
for o in list(keep):keep.update(o.children_recursive)
for o in keep:
    o.animation_data_clear()
    if o.parent not in keep:o.parent=None
for k in keys:
    H[k].location.x=1.325 if k[0]=='F' else -1.325
    H[k].location.z=.344
    H[k].rotation_euler=(0,0,0);S[k].rotation_euler=(0,0,0)
    for m in list(s.objects['Casing.'+k].modifiers):s.objects['Casing.'+k].modifiers.remove(m)
B.location=(0,0,.344);B.rotation_euler=(0,0,0)
bpy.data.batch_remove(ids=[o for o in s.objects if o not in keep])
bpy.data.orphans_purge(do_recursive=True)
def obj(label,mesh=None,par=None):
    o=bpy.data.objects.new(label,mesh);s.collection.objects.link(o);o.parent=par;return o
def mat(n,c,r=.35,metal=0,e=(0,0,0),kind=0):
    m=bpy.data.materials.new(n);m.diffuse_color=(*c,1);m.roughness=r;m.metallic=metal;m['radiance']=e;m['kind']=kind
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF');b.inputs['Base Color'].default_value=(*c,1);b.inputs['Roughness'].default_value=r;b.inputs['Metallic'].default_value=metal
    b.inputs['Emission Color'].default_value=(*e,1);b.inputs['Emission Strength'].default_value=1
    return m
def mesh(n,pts,faces,m,par=None,smooth=False):
    me=bpy.data.meshes.new(n); me.from_pydata(pts,[],faces); me.materials.append(m);me.update()
    if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),'?'))
    return obj(n,me,par)
def ball(n,c,r,m,par=B,rot=(0,0,0),res=24):
    a,b=res,res//2
    v=[(r[0]*cos(2*pi*i/a)*sin(pi*j/b),r[1]*sin(2*pi*i/a)*sin(pi*j/b),-r[2]*cos(pi*j/b)) for j in range(b+1) for i in range(a)]
    f=[(j*a+i,j*a+(i+1)%a,(j+1)*a+(i+1)%a,(j+1)*a+i)for j in range(b) for i in range(a)]
    o=mesh(n,v,f,m,par,True);o.location=c;o.rotation_euler=rot;return o
root=obj('Rosso');B.parent=root
for h in H.values():h.parent=root
rigs={'red':dict(root=root,body=B,hubs=H,spins=S,brakes=[])}
# The windscreen of the imported model has an opaque shader. Open the windscreen for the optical pass.
lamp=mat('Projector lens',(.74,.84,.98),.12,.5,(28,38,50),11)
tail=mat('Tail ring',(.65,.005,.002),.1,.28,(3.9,.038,.008),12)
pale=mat('Dipped running strip',(.35,.52,.72),.12,.5,(9,14,20),11)
visor=mat('Mirror visor',(.024,.041,.065),.08,.81)
suit=mat('Black twill',(.019,.023,.034),.55)
shell=mat('Cobalt helmet',(.021,.045,.08),.22,.55)
strap=mat('Harness webbing',(.15,.033,.017),.53)
s.objects['lights'].data.materials[0]=lamp
s.objects['leds'].data.materials[0]=pale
s.objects['brakes'].data.materials[0]=tail
s.objects['lights_red'].data.materials[0]=tail
g=s.objects['glass'].data
g.materials.append(mat('Curved outer lens',(.018,.03,.043),.115,.42,(0,0,0),13))
g.materials.append(mat('Laminated windscreen',(.016,.034,.045),.08,.56,(0,0,0),14))
for face in g.polygons:face.material_index=1 if abs(face.center.x)>1.62 else 2
for q in (-1,1):
    # Low/high beam optics, brake annulus and reflector housing.
    ball('Front projector',(2.026,q*.677,.255),(.024,.035,.034),lamp)
    for j in range(10):
        v=j/9
        ball('Headlamp LED',(1.694+.245*v,q*(.818-.091*v),.41-.111*v),(.013,.012,.008),pale,res=12)
    x,y,z=-1.883,q*.766,.519
    verts=[];faces=[]
    for i in range(56):
        a=2*pi*i/56
        for r in (.061,.079):
            verts.append((x+.010*sin(a),y+r*cos(a),z+r*sin(a)))
        faces.append((i*2,i*2+1,(i*2+3)%112,(i*2+2)%112))
    mesh('Stop • annulus',verts,faces,tail,B)
ball('Jacket',(.009,.355,.354),(.151,.206,.292),suit,rot=(0,-.24,0))
ball('Collar',(.074,.355,.57),(.077,.095,.110),suit)
ball('Track helmet',(.113,.35,.701),(.137,.127,.148),shell)
ball('Face shield',(.173,.35,.711),(.096,.122,.065),visor,rot=(0,.08,0))
ball('Chin',(.185,.35,.63),(.074,.105,.052),shell)
for q in [-1,1]:
    ball('Belt',(.138,.355+.107*q,.423),(.018,.027,.165),strap,rot=(0,.22,0))
    ball('Sleeve',(.127,.355+q*.176,.409),(.15,.062,.068),suit,rot=(0,.55,0))
    ball('Sleeve fore',(.36,.355+q*.17,.393),(.144,.052,.051),suit,rot=(0,-.43,0))
    ball('Glove',(.494,.355+q*.158,.475),(.053,.04,.049),suit)
    ball('Pivot',(.134,.35+q*.122,.685),(.019,.006,.019),visor)
# UV-free expansion-jointed damp asphalt. Add real thickness to studs and kerbs.
roadmat=mat('Bitumen',(.08,.087,.099),.27,.025,kind=1)
white=mat('Glass bead marking',(.55,.57,.552),.29,.005,kind=2)
ocre=mat('Edge paint',(.76,.351,.038),.33,0,kind=2)
dark=mat('Repaired seam',(.025,.029,.031),.28)
stud=mat('Reflector',(.88,.64,.22),.18,.27,(.58,.28,.023))
def ribbons(name,groups,m):
    vs=[];fs=[]
    for begin,end,d,w,z in groups:
        steps=max(1,math.ceil((end-begin)/.75));n=len(vs)
        for j in range(steps+1):
            u=begin+(end-begin)*j/steps
            for v in (-.5,.5):
                x,y,_=route.frame(u,d+w*v);vs.append((x,y,z))
            if j>0:
                h=n+(j-1)*2;fs.append((h,h+2,h+3,h+1))
    return mesh(name,vs,fs,m)
L=route.LENGTH
ribbons('Road',[(0,L,0,14.5,0)],roadmat)
ribbons('White lines',[(i+.25,i+3.38,d,.131,.002)for d in (-3.32,0,3.32) for i in range(0,765,9)]+[(0,L,-6.22,.135,.002)],white)
ribbons('Golden line',[(0,L,6.18,.136,.002),(0,L,6.43,.066,.002)],ocre)
ribbons('Glints',[(x,x+.095,d,.112,.011)for d in (-6.44,6.57,-3.32,0,3.32)for x in range(4,768,9)],stud)
ribbons('Seal',[(x,x+.041,0,13.8,.001)for x in range(16,770,35)],dark)
ribbons('Rumble paint',[(i+j*.97,i+j*.97+.33,d,2.03,.003)for i in (62,185,421,577)for j in range(7) for d in (-4.72,4.72)],white)
if not os.getenv('HERO'):
    import pursuers
    for tag in ['black','silver']:rigs[tag]=pursuers.make(tag,A)
if not os.getenv('BARE'):
    import city
    city.make(A)
bpy.context.view_layer.update()
print('scene objects',len(s.objects),flush=True)

# Local-space indexed geometry, including fixed callipers and spinning components.
from collections import defaultdict
geo=[]; mats=[]; look={}; names=[];lights=[];links=[]; ranges=[];state={}
def material(m,car):
    k=(m.name if m else 'missing',car)
    if k in look:return look[k]
    col=[.20,.23,.25];r=.35;mt=.3;em=[0,0,0];kind=0
    if m:
        col=m.diffuse_color[:3];r=m.roughness;mt=m.metallic
        if m.use_nodes:
            b=next((a for a in m.node_tree.nodes if a.type=='BSDF_PRINCIPLED'),None)
            if b:
                col=b.inputs['Base Color'].default_value[:3];r=b.inputs['Roughness'].default_value;mt=b.inputs['Metallic'].default_value
                em=np.array(b.inputs['Emission Color'].default_value[:3])*b.inputs['Emission Strength'].default_value
            for a in m.node_tree.nodes:
                if a.type=='EMISSION':em=np.array(a.inputs[0].default_value[:3])*a.inputs[1].default_value
        kind=m.get('kind',0)
        nn=(m.name+' '+str(m.get('vehicle_role',''))).lower()
        if car>=0:
            if 'rosso' in nn:col=[.47,.006,.0038];r=.21;mt=.50;kind=8
            if 'vulcanised' in nn or 'tyre' in nn or 'tire' in nn or 'rubber' in nn:col=[.021,.022,.024];r=.59;kind=9
            if 'coat' in nn or 'paint' in nn or 'enamel' in nn:kind=8
            if nn.startswith('glass'):col=[.009,.017,.03];mt=.61;r=.08;kind=16
            if nn.startswith('lens'):kind=13
            if 'brake' in nn and max(em)>0:kind=12
            if max(em)>0 and em[0]>2*em[1] and car>0:kind=12
            elif max(em)>0 and car>0:kind=11
        else:
            if 'brick' in nn or 'sandstone' in nn or 'pavement' in nn or 'masonry' in nn:
                kind=3 if 'brick' in nn else (4 if 'sandstone' in nn else 5)
            if 'glass' in nn or 'pane' in nn:mt=max(.58,mt)
            if 'office' in nn or 'smoked glass' in nn or 'window' in nn:kind=20
            if 'concrete' in nn:kind=21
            if 'commercial glow' in nn:kind=22
            if 'practical' in nn:kind=23
            if 'guard steel' in nn:kind=24
    look[k]=len(mats);mats.append([*col,r,*em,mt,kind,car,0,0]);names.append(k);return look[k]
def convert(o,base,car):
    if o.type not in ('MESH','CURVE','FONT','SURFACE') or o.hide_render:return
    evalo=o.evaluated_get(graph)
    temp=o.type!='MESH'
    me=evalo.to_mesh() if temp else evalo.data
    if not me or not len(me.loop_triangles):return
    N=len(me.loop_triangles);L=len(me.loops)
    pos=np.empty((len(me.vertices),3),'f'); me.vertices.foreach_get('co',pos.ravel())
    normals=np.empty((L,3),'f')
    me.corner_normals.foreach_get('vector',normals.ravel())
    idx=np.empty((N,3),'i');me.loop_triangles.foreach_get('vertices',idx.ravel())
    corners=np.empty((N,3),'i');me.loop_triangles.foreach_get('loops',corners.ravel())
    mi=np.empty(N,'i');me.loop_triangles.foreach_get('material_index',mi)
    lut=np.array([material(m,car) for m in me.materials] or [material(None,car)],'f')
    M=np.array(base@evalo.matrix_world,'f')
    out=np.zeros((N,3,8),'f');out[:,:,:3]=(pos@M[:3,:3].T+M[:3,3])[idx]
    nn=normals@np.linalg.pinv(M[:3,:3]);nn/=np.maximum(1e-7,np.linalg.norm(nn,axis=1)[:,None]);out[:,:,4:7]=nn[corners]
    out[:,:,3]=lut[np.minimum(mi,len(lut)-1)][:,None]
    if temp:evalo.to_mesh_clear()
    return out
graph=bpy.context.evaluated_depsgraph_get()
def add(g):
    ranges.append((sum(i[1] for i in ranges),len(g)))
    g.tofile(data)
    return len(ranges)-1
def dent(g,car,amp,stage):
    # Localised crush with concertina folds, shared by paint, lights and trim.
    a=g.copy();p=a.reshape(-1,8)[:,:3]
    x,y,z=p.T
    front=-1 if car==0 else 1
    side=1 if car==0 else -1
    end=2.06 if car==0 else 2.35
    if car==2 or stage==2:
        side=1 if car==2 else -1
        # The second collision is door-to-door. Fold the near side inward.
        k=np.clip((side*y-.58)/.32,0,1)*np.exp(-((x-(.96 if car==2 else .83))/1.64)**2)*np.clip((1.48-z)/.54,0,1)
        f=np.cos(21*z+4*x)*np.sin(5*x+z)
        p[:,1]-=side*amp*k*(.139+.028*f)
        p[:,0]+=amp*k*(.022*f-.019)
        p[:,2]+=amp*k*(.034*f+.021)
        return a
    if stage==2 and car==1:side=1
    ax=np.clip((front*x-end+1.08)/1.02,0,1)
    ed=np.clip((side*y+1.1)/1.64,0,1)
    k=amp*(ax**1.32)*(.33+.67*ed**1.5)
    c=np.sin(23*x+12*z-5*y)*np.cos(11*y+8*z)
    h=np.sin(14*x-29*z+.85*np.sin(8*y))
    p[:,0]-=front*k*(.217+.024*h+.027*c)
    p[:,1]-=k*(side*.059-.039*c)
    p[:,2]+=k*(.074+.042*c+.037*h)
    # Recompute crumpled face normals with a continuous falloff.
    v=a[:,:,:3]; fn=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]);fn/=np.maximum(1e-7,np.linalg.norm(fn,axis=1)[:,None])
    blend=np.clip(k.reshape(-1,3,1)*2.45,0,.9)
    a[:,:,4:7]=a[:,:,4:7]*(1-blend)+fn[:,None,:]*blend
    return a
def savegroup(name,objects,base,ci,position,crush=False):
    pieces=[a for ob in objects if (a:=convert(ob,base,ci)) is not None]
    if not pieces:return
    g=np.concatenate(pieces,axis=0)
    # Flatten the loaded radial tyre, including visible shoulders at the footprint.
    if ci>0 and '.spin.' in name:
        rad=.37 if ci==1 else .335
        g[:,:,0]*=rad/np.max(abs(g[:,:,0]))
        g[:,:,2]*=rad/np.max(abs(g[:,:,2]))
    if name.startswith('red.hub'):
        zz=g[:,:,2];yy=g[:,:,1];yy*=1+np.maximum(-.304-zz,0)*.77;zz[:]=np.maximum(-.3438,zz)
    if crush:
        dyn=(np.min(g[:,:,0],axis=1)<-.975) if ci==0 else ((np.max(g[:,:,0],axis=1)>1.26)|(np.min(g[:,:,1],axis=1)<-.57)) if ci==1 else (np.max(g[:,:,1],axis=1)>.57)
        links.append(dict(name=name,groups=[add(g[~dyn])],offset=list(position)))
        g=g[dyn]
    ids=[add(g)]
    if crush:
        for amp in np.arange(1,9)/8:ids.append(add(dent(g,ci,amp,1)))
        if ci==1:
            hit=dent(g,ci,1.,1)
            for amp in np.arange(1,7)/6:ids.append(add(dent(hit,ci,.68*amp,2)))
    links.append(dict(name=name,groups=ids,offset=list(position)))
    print(name,len(g),ids,flush=True)
data=open(O/'geo.part','wb')
done=set()
for ci,(tag,car) in enumerate(rigs.items()):
    b=car['body'];root=car['root'];inv=root.matrix_world.inverted()
    done.update([root,*root.children_recursive])
    pos=(inv@b.matrix_world).translation
    savegroup(tag+'.body',[b,*b.children_recursive],inv,ci,(0,0,0),True)
    for k in keys:
        h=car['hubs'][k];sp=car['spins'][k];q=inv@h.matrix_world;org=q.translation;space=Matrix.Translation(-org)@inv
        turn=[sp,*sp.children_recursive]
        if ci==0 and k[1]=='L':
            # Mirror the detailed rim, the loaded tyre, disc and fixed caliper.
            for subgroup in ('spin','hub','tyre'):
                src=next(x for x in links if x['name']=='red.'+subgroup+'.'+k[0]+'R')
                links.append(dict(name='red.'+subgroup+'.'+k,groups=src['groups'],offset=list(org)))
            continue
        if ci==0:
            cc=s.objects['Casing.'+k];turn.append(cc)
            g=convert(cc,space,ci);turn.pop()
            steps=10;ids=[]
            for step in range(steps):
                theta=step*2*pi/68/steps
                rr=np.array([[cos(theta),0,sin(theta)],[0,1,0],[-sin(theta),0,cos(theta)]],'f')
                a=g.copy();a[:,:,:3]=g[:,:,:3]@rr.T;a[:,:,4:7]=g[:,:,4:7]@rr.T
                zz=a[:,:,2];yy=a[:,:,1];yy*=1+np.maximum(-.304-zz,0)*.77;zz[:]=np.maximum(-.3438,zz)
                ids.append(add(a))
            links.append(dict(name='red.tyre.'+k,groups=ids,offset=list(org)))
        savegroup(tag+'.spin.'+k,turn,space,ci,org)
        if ci==0:turn.append(cc)
        savegroup(tag+'.hub.'+k,[o for o in [h,*h.children_recursive] if o not in turn],space,ci,org)
# Preserve all static city detail. Split large buffers into chunks to cap staging memory.
static=[o for o in s.objects if o not in done];pieces=[];count=0
for ob in static+[None]:
    if ob and ob.type=='LIGHT':
        l=ob.data
        if l.type in ('AREA','SPOT','POINT'):lights.append([*ob.matrix_world.translation,l.energy,*l.color,getattr(l,'size',.3)])
    if ob:
        piece=convert(ob,Matrix.Identity(4),-1)
        if piece is None:continue
        pieces.append(piece);count+=len(piece)
    if count>=220000 or (not ob and pieces):
        links.append(dict(name='set',groups=[add(np.concatenate(pieces,axis=0))],offset=[0,0,0]))
        pieces=[];count=0
if not lights:
    for i in range(0,770,16):
        x,y,_=route.frame(i,(-1 if i%32 else 1)*4.4)
        lights.append([x,y,6.6,950,1,.69,.46,1.5])
# Construction fragments are instanced solids, not image overlays.
for label,c,emit in [('chip',(.064,.065,.068),(0,0,0)),('chipglass',(.1,.2,.28),(.05,.07,.1)),('ember',(1,.51,.11),(37,10,.65)),('flake',(.47,.006,.002),(0,0,0))]:
    mx=material(mat('Debris '+label,c,.18,.66,emit,15),-1)
    a=np.zeros((4,3,8),'f')
    v=np.array([[1,0,0],[-.85,-.58,0],[-.34,.72,.1],[-.22,.08,.49]])
    a[:,:,:3]=v[np.array([[0,1,2],[1,3,2],[2,3,0],[0,3,1]])]; a[:,:,3]=mx
    a[:,:,4:7]=np.cross(a[:,1,:3]-a[:,0,:3],a[:,2,:3]-a[:,0,:3])[:,None,:]
    state[label]=add(a)
data.close()
import shutil
with open(O/'night.bin','wb')as dst:
    np.array([sum(i[1] for i in ranges)*3,len(ranges),len(mats),len(lights)],'u4').tofile(dst)
    np.array(ranges,'u4').tofile(dst)
    with open(O/'geo.part','rb')as part:shutil.copyfileobj(part,dst,2**20)
    np.array(mats,'f').tofile(dst);np.array(lights,'f').tofile(dst)
(O/'geo.part').unlink()
(O/'groups.json').write_text(json.dumps(dict(parts=links,shards=state,triangles=ranges,lights=lights,materials=list(zip(names,mats))),indent=1))
print('Done',len(mats),len(lights),sum(i[1] for i in ranges))

