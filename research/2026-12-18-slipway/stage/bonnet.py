"""A stamped, double-skinned loose panel in the rigid vehicle frame."""
import bpy,math,numpy as np
from mathutils import Vector,Matrix,Quaternion,Euler
from stage import load
moving=[]
def fit(body):
    for p in body.loose_panels:
        if not (p.obj.name.startswith('fleet.police.12.') and 'bonnet' in p.source.get('source_part','')):continue
        row=body.state[p.fracture_frame,12]
        R=Euler((float(row[4]),float(row[5]),float(row[3])),'YXZ').to_matrix()
        orig=p.initial_matrix.copy()
        local=np.array([R.transposed() @ (orig @ v.co-Vector(row[:3]))for v in p.obj.data.vertices])
        lo,hi=local.min(0),local.max(0);c=(hi+lo)*.5
        print('RELEASE',p.obj.name,p.fracture_frame,lo,hi,list(p.velocity),flush=True)
        assert .5<hi[0]-lo[0]<2.1 and .4<hi[1]-lo[1]<2.2
        zinc=load.steel('Crimped zinc',(.25,.278,.284),.38,.75)
        liner=load.steel('Underbonnet',(.051,.058,.067),.43,.41)
        paint=load.steel('Enamel',(.065,.077,.088),.234,.77)
        verts=[];faces=[];labels=[]
        def pt(u,v,d):
            y=(.5*v)*(hi[1]-lo[1]);x=u*.5*(hi[0]-lo[0])*(.99-.072*v*v-.055*v)
            crease=math.exp(-((v+.42*u-.31)/.107)**2)
            z=-(hi[2]-lo[2])*.45*v+.033-.056*u*u+.106*crease+.14*max(0,v+.52*u-.51)**1.46
            z+=.022*math.sin(16*u+5*v)*max(v,0)**2
            return (x-.065*max(0,v+u-.48)**2,y-.096*crease-.19*max(0,v+.45*u-.41),z+d)
        def sheet(n,m,calc,tag,reverse=False):
            k=len(verts)
            for j in range(m+1):
                for i in range(n+1):
                    verts.append(calc(i/n,j/m))
                    if not i or not j:continue
                    a=k+j*(n+1)+i
                    f=(a-n-2,a-n-1,a,a-1)
                    faces.append(f[::-1] if reverse else f);labels.append(tag)
        for h,mat in ((0,0),(-.018,1)):
            sheet(36,32,lambda x,y:pt(2*x-1,2*y-1,h),mat,mat==1)
        def rib(a,b,w,drop,tag):
            dx=b[0]-a[0];dy=b[1]-a[1];l=math.hypot(dx,dy)
            def point(t,x):
                s=(2*x-1)*w
                return pt(a[0]+dx*t-dy*s/l,a[1]+dy*t+dx*s/l,-.013-drop*min(1,4*x,4-4*x))
            sheet(34,6,point,tag,True)
        for a,b in [((-.91,-.88),(.91,-.88)),((-.91,.86),(.91,.86)),((-.91,-.88),(-.91,.86)),((.91,-.88),(.91,.86)),((-.86,-.84),(.82,.82)),((.84,-.84),(-.82,.82)),((0,-.85),(0,.86))]:
            rib(a,b,.064,.043,2)
        for s in (-1,1):
            sheet(36,2,lambda t,q:pt(2*t-1,s,-.021*q),2)
            sheet(36,2,lambda t,q:pt(s,2*t-1,-.021*q),2)
            rib((s*.59,-.9),(s*.59,-.69),.039,.087,2)
        mesh=bpy.data.meshes.new('Folded hood with folded seam')
        mesh.from_pydata(verts,[],faces);mesh.update()
        for m in [paint,liner,zinc]:mesh.materials.append(m)
        for face,k in zip(mesh.polygons,labels):face.material_index=k;face.use_smooth=k!=2
        p.obj.data=mesh
        for mod in list(p.obj.modifiers):p.obj.modifiers.remove(mod)
        center=Vector(row[:3])+R @ Vector(c)
        # Heavy engine-end edge hits first. Use the lowest material point, not the pivot.
        v=Vector(p.velocity);axis=Vector(p.axis).normalized()
        speed=p.angular_speed
        arr=np.asarray(verts)
        def pose(t):
            return Quaternion(axis,speed*t) @ R.to_quaternion()
        def zmin(q):return float((arr @ np.array(q.to_matrix()[2])).min())
        def height(t):return center.z+v.z*t-4.905*t*t
        hit=next(j/960 for j in range(1,2401) if height(j/960)+zmin(pose(j/960))<=.012)
        land=pose(hit)
        flat=Euler((math.pi if land.to_matrix()[2][2]<0 else 0,0,land.to_euler().z+.303)).to_quaternion()
        table=[]
        for k in range(7681-p.fracture_frame):
            t=k/120;u=max(0,t-hit)
            az=pose(t) if not u else land.slerp(flat,1-math.exp(-9.4*u))
            dt=min(.83,u)
            reach=min(hit,t)+.66*dt*(1-dt/(2*.83))
            loc=center+v*reach
            floor=.014-zmin(az)
            loc.z=max(floor,height(t)) if not u else floor+.11*abs(math.sin(16.5*u))*math.exp(-5.55*u)
            table.append(Matrix.Translation(loc) @ az.to_matrix().to_4x4())
        moving.append((p,table))
        print('GROUND',hit,list(table[-1].translation),flush=True)
    assert moving, 'No bonnet attached'
def step(index):
    for p,table in moving:
        if index>=p.fracture_frame:p.obj.matrix_world=table[index-p.fracture_frame]
