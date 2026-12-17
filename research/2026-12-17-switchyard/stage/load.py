"""One rigid vault, permanent lifting lugs and two steel leads."""
import bpy, math, bmesh
from mathutils import Vector, Matrix
from math import pi, sin, cos
import numpy as np

def link(name,dt=None,root=None,pos=(0,0,0)):
    ob=bpy.data.objects.new(name,dt)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent=root
    ob.location=pos
    return ob

def steel(name,color,rough=.3,metal=.8,worn=False,emit=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    N=m.node_tree.nodes; L=m.node_tree.links.new
    bs=N.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    if worn:
        coord=N.new('ShaderNodeTexCoord')
        noise=N.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=5.4;noise.inputs['Detail'].default_value=5.
        L(coord.outputs['Object'],noise.inputs[0])
        ramp=N.new('ShaderNodeValToRGB')
        for e,g,a in zip(ramp.color_ramp.elements,[.65,1.18],[.24,.79]):
            e.position=a;e.color=(*(x*g for x in color),1)
        L(noise.outputs[0],ramp.inputs[0]);L(ramp.outputs[0],bs.inputs[0])
        bump=N.new('ShaderNodeBump');tiny=N.new('ShaderNodeTexNoise')
        tiny.inputs['Scale'].default_value=180;tiny.inputs['Detail'].default_value=3
        L(coord.outputs['Object'],tiny.inputs[0]);L(tiny.outputs[0],bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.32;bump.inputs['Distance'].default_value=.003
        L(bump.outputs[0],bs.inputs['Normal'])
    if emit:
        bs.inputs['Emission Strength'].default_value=emit
        bs.inputs['Emission Color'].default_value=(*color,1)
    return m

def shape(name,p,d,m,root,bevel=0,n=0,rot=(0,0,0)):
    mesh=bpy.data.meshes.new(name);b=bmesh.new()
    if n:bmesh.ops.create_cone(b,cap_ends=True,cap_tris=False,segments=n,radius1=d[0],radius2=d[0],depth=d[2])
    else:
        bmesh.ops.create_cube(b,size=1)
        bmesh.ops.scale(b,verts=b.verts[:],vec=d)
    if bevel:
        bmesh.ops.bevel(b,geom=b.edges[:],offset=bevel,segments=3,affect='EDGES',profile=.5,clamp_overlap=True)
    b.to_mesh(mesh);b.free();mesh.materials.append(m)
    ob=link(name,mesh,root,p);ob.rotation_euler=rot
    return ob

def rod(name,a,b,r,m,root):
    a,b=Vector(a),Vector(b)
    o=shape(name,(a+b)*.5,(r,0,(b-a).length),m,root,r*.12,16)
    o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
    return o

def tube(name,points,r,m,root,cyclic=False,res=2):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D'
    data.bevel_depth=r;data.bevel_resolution=res
    sp=data.splines.new('POLY');sp.points.add(len(points)-1)
    sp.points.foreach_set('co',np.column_stack([np.array(points),np.ones(len(points))]).astype('f').ravel())
    sp.use_cyclic_u=cyclic;data.materials.append(m)
    return link(name,data,root)

def make():
    root=link('Vault / 07')
    shell=steel('Gunmetal casting',(.096,.103,.111),.33,.78,True)
    plate=steel('Abrasive surface',(.17,.18,.19),.33,.8,True)
    trim=steel('Cold pressed rim',(.45,.456,.439),.26,.88,True)
    black=steel('Hardened edge',(.035,.038,.043),.38,.69)
    brass=steel('Phosphor bronze',(.49,.234,.054),.32,.79,True)
    paint=steel('Ivory stencil',(.67,.63,.55),.51,.25)
    def box(p,d,m=shell,b=.009):return shape('Plate',p,d,m,root,b)
    # The MuJoCo skid shoes sit 1.23 m below the centre of the 2.8 m vault.
    for axis in (0,1):
        for side in (-1,1):
            p=[0.,0.,.17];p[axis]=side*(1.75 if not axis else 1.7)
            d=[3.22,3.14,.11];d[axis]=.62
            skirt=box(p,d,black,.022)
            skirt.rotation_euler[1-axis]=side*(.43 if not axis else -.43)
            for u in (-1,0,1):
                v=p.copy();v[1-axis]=u*1.22;v[axis]+=side*.162;v[2]=.172
                w=[.157,.16,.012];w[axis]=.178
                box(v,w,brass,.004).rotation_euler=skirt.rotation_euler
    def dial(x,y,z,r,h,m,n=72):
        return shape('Lock',(x,y,z),(r,0,h),m,root,min(r*.13,h*.24,.012),n,(pi/2,0,0))
    box((0,.035,1.40),(3.026,2.82,2.71),shell,.034)
    for s in (-1,1):
        for u in (-1,1):
            box((1.46*s,.048,1.4+u*1.30),(.165,2.9,.18),plate,.019)
            box((1.47*s,.04+1.365*u,1.4),(.16,.115,2.68),plate,.013)
        box((s*1.52,.03,1.4),(.022,2.502,2.31),plate)
        for j in (-1,0,1):
            box((s*1.533,.03+j*.808,1.4),(.013,.785,2.226),shell,.005)
        for y in (-1.13,1.19):
            for z in (.43,1.39,2.35):
                shape('Securing stud',(s*1.544,y,z),(.026,0,.02),trim,root,.003,6,(0,pi/2,0))
        box((s*1.194,1.46,.54),(.33,.087,.47),black)
        box((s*1.22,1.511,.54),(.18,.055,.30),trim)
        box((s*1.12,0,.05),(.48,2.78,.10),black,.021)
        for k in range(3):
            box((s*1.542,-1+k*.161,.35),(.012,.09,.095),brass,.002)
    for x in (-.87,0,.87):
        box((x,0,2.769),(.84,2.54,.034),plate,.012)
        for y in (-1.16,1.16):
            for j in (-1,1):shape('Stud',(x+.32*j,y,2.79),(.023,0,.011),trim,root,.003,6)
    box((0,-1.369,1.41),(2.85,.08,2.53),black,.027)
    box((0,-1.40,1.41),(2.77,.075,2.44),plate,.023)
    for r,y,h,m in [(1.135,-1.427,.085,black),(1.092,-1.461,.05,trim),(1.044,-1.477,.037,shell),(.931,-1.494,.013,brass),(.914,-1.497,.015,plate),(.852,-1.508,.016,shell),(.35,-1.514,.045,black),(.291,-1.54,.052,trim),(.228,-1.578,.055,shell),(.115,-1.614,.085,brass),(.065,-1.664,.018,black)]:
        dial(0,y,1.41,r,h,m,96)
    for j in range(24):
        a=j*pi/12
        dial(.988*cos(a),-1.505,1.41+.988*sin(a),.031,.023,trim,6)
        if not j%4:
            rod('Spoke',(.11*cos(a),-1.603,1.41+.11*sin(a)),(.60*cos(a),-1.603,1.41+.60*sin(a)),.035,trim,root)
    tube('Handle',[(.58*cos(a),-1.606,1.41+.58*sin(a)) for a in np.arange(96)*pi/48],.034,trim,root,True)
    for z in (.57,2.25):
        box((-1.278,-1.472,z),(.247,.135,.401),shell,.019)
        shape('Hinge',(-1.362,-1.544,z),(.073,0,.484),trim,root,.009,24)
        for dz in (-.125,.125):shape('Band',(-1.362,-1.544,z+dz),(.078,0,.041),black,root,.005,24)
    for z in (.39,1.72,2.07):
        box((1.249,-1.46,z),(.199,.076,.216),black)
        dial(1.249,-1.513,z,.079,.076,trim)
        dial(1.249,-1.55,z,.049,.025,black)
    for s in [-1,1]:
        for z in [.154,2.643]:
            for j in range(4):dial(s*(.15+j*.354),-1.448,z,.024,.018,trim,6)
        label=bpy.data.curves.new('ID','FONT');label.body='T  07';label.size=.194;label.extrude=.0004;label.align_x='CENTER'
        label.materials.append(paint)
        o=link('Identification',label,root,(s*1.542,.796,1.86));o.rotation_euler=(pi/2,0,s*pi/2)
    # Ribbed front casting with a bolted access plate. One asset for every view.
    box((0,1.431,1.524),(2.849,.056,2.245),black,.018)
    for j in range(-2,3):
        box((.545*j,1.468,1.536),(.525,.045,2.074),shell,.012)
        for h in (.579,2.491):
            dial(.545*j,1.501,h,.031,.026,trim,6)
    for x in [-1.38,-.85,.85,1.38]:
        box((x,1.493,1.553),(.046,.053,2.156),plate,.012)
    box((0,1.5,1.77),(.76,.033,.43),plate,.014)
    for z in (1.66,1.77,1.88):
        box((0,1.523,z),(.565,.029,.03),black,.004)
    for side in [-1,1]:
        for a in (.081,2.69):
            box((1.524*side,-.081,a),(.041,2.54,.032),trim,.005)
    return root

def transform(row,offset):
    x,y,z,a,p,r=row[:6]
    return Vector((x,y,z))+Matrix.Rotation(float(a),3,'Z') @ Matrix.Rotation(float(p),3,'X') @ Matrix.Rotation(float(r),3,'Y')@Vector(offset)

class Leads:
    def __init__(self,car0,car1,rest):
        self.ob=[]
        self.rest=rest
        self.carrier=link("Moving cable coordinates")
        m=steel('Galvanised steel strand',(.145,.156,.162),.43,.71)
        d=steel('Grease',(.059,.063,.066),.46,.45)
        for j,car in enumerate([car0,car1]):
            shape('Hitch beam',(0,-2.49,.54),(.15,.36,.106),d,car,.015)
            shape('Clevis pin',(0,-2.625,.54),(.044,0,.24),m,car,.003,12,(0,pi/2,0))
            sp=tube('Braided cable',[(0,0,0)]*21,.039,m,self.carrier,False,2)
            ends=[shape('Compression sleeve',(0,0,0),(.057,0,.29),d,self.carrier,.006,18) for _ in range(2)]
            self.ob.append((sp,ends))
    def update(self,rows,force):
        for j,(lead,ends) in enumerate(self.ob):
            a=transform(rows[j],(0,-2.64,.54));b=transform(rows[2],((-1 if j==0 else 1)*1.22,1.53,.55))
            a-=self.carrier.location;b-=self.carrier.location
            # Visual cable guides follow both actual anchor positions. A turn can put
            # the vault abreast of a truck. Route around its rear corner.
            side=2*j-1
            tx=transform(rows[j],(1,0,0))-Vector(rows[j,:3])
            ty=transform(rows[j],(0,1,0))-Vector(rows[j,:3])
            vx=transform(rows[2],(1,0,0))-Vector(rows[2,:3])
            vy=transform(rows[2],(0,1,0))-Vector(rows[2,:3])
            c=a.copy();d=b.copy()
            if (b-a).dot(ty)>0: c+=tx*(1.09 if (b-a).dot(tx)>0 else -1.09)
            if (c-b).dot(vy)<0 and side*(c-b).dot(vx)>0:d+=vx*(side*.38)
            dist=(d-c).length
            rest=self.rest-(a-c).length-(d-b).length
            drop=min(.49,math.sqrt(max(0.,.375*dist*(rest-dist)))+.032/(1+float(force[j])/12000))
            # Resolve excess slack on the road into a narrow side bow.
            count=20-int(c!=a)-int(d!=b)
            u=np.linspace(0,1,count+1)[:,None]
            span=np.array(c)+(np.array(d)-np.array(c))*u
            span[:,2]=np.maximum(.04,span[:,2]-4*u[:,0]*(1-u[:,0])*drop)
            if rest>dist+.05:
                delta=np.array(d-c)
                bow=np.sin(np.pi*u)*np.array([-delta[1],delta[0],0])*side/max(.01,dist)
                lo,hi=0.,1.8
                for _ in range(13):
                    mid=(lo+hi)/2
                    if np.linalg.norm(np.diff(span+mid*bow,axis=0),axis=1).sum()<rest:lo=mid
                    else:hi=mid
                span+=bow*lo
            if c!=a:span=np.vstack([np.array(a),span])
            if d!=b:span=np.vstack([span,np.array(b)])
            lead.data.splines[0].points.foreach_set('co',np.c_[span,np.ones(21)].astype('f').ravel())
            lead.data.update_tag()
            for i,o in enumerate(ends):
                vec=((c-a if c!=a else d-c) if i==0 else (b-d if d!=b else d-c)).normalized()
                o.location=(a+vec*.144 if i==0 else b-vec*.144)
                o.rotation_euler=vec.to_track_quat('Z','X').to_euler()
