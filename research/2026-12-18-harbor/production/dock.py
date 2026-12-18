"""Final 21 s along the east shipping jetty. All coordinates in the original world."""
import os,numpy as np,math
from finale import smooth
def camera(s,t,events):
    q=s[min(len(s)-1,round(t*120))];g,b,v=q[:3,:2]
    c=.245*g+.245*b+.51*v
    if __import__('os').getenv('WHEEL_DOCK'):
        if t<14:
            k=smooth(10.37,13.13,t)
            return np.r_[b+[2.75-.83*k,2.88-.38*k],.574+.18*k],np.r_[b+[1.8,1.13],.54],29.5+1.4*k,-1.62+1.1*k
        k=smooth(17.49,21.4,t)
        return np.r_[c+[-23.-28.*k,-5.8+16.*k],24.8+43.5*k],np.r_[c+[.38+5*k,1.],1.36],27.7-3*k,-.95+1.37*k
    if t<10.51:
        k=smooth(6.72,10.68,t)
        return np.r_[c+[-16.+1.6*k,4.1-2.7*k],2.02+4.6*k],np.r_[c,1.17],22.1-1.1*k,-1.4+.7*k
    if t<14:
        return np.r_[b+[2.66,3.37],.65],np.r_[b+[1.26,1.13],.79],32.,-1.32
    k=smooth(17.6,21.6,t)
    return np.r_[c+[-22.-28.*k,-4.2+16.*k],22.7+46.5*k],np.r_[c+[6.+5*k,1.],1.36],27.4-3*k,-.95+1.37*k
def dock():
    from stage import load
    from street import street as st
    import bpy
    rng=np.random.default_rng(12094)
    c=bpy.data.collections.new('Outer Roads');bpy.context.scene.collection.children.link(c)
    mat=st._materials()
    for n,rgb,r,m,e in [('sea',(.026,.075,.091),.185,.65,0),('safety',(.72,.309,.028),.38,.56,0),
                         ('channel',(.021,.035,.041),.36,.48,0),('beacon',(.99,.085,.009),.32,.19,6.3),
                         ('tungsten',(.94,.78,.48),.23,.31,7.),('bridge',(.184,.28,.29),.54,.47,0)]:
        mat[n]=load.steel(n,rgb,r,m,True,e)
    for i,v in enumerate([(.279,.055,.018),(.025,.069,.154),(.03,.12,.111),(.38,.268,.114),(.135,.153,.178),(.28,.308,.281)]):
        mat[i]=load.steel('Salt stain '+str(i),v,.51,.39,True,0)
    if os.getenv("WEAR"):
        import saltwear
        saltwear.colors(mat)
    n=mat['sea'].node_tree.nodes;l=mat['sea'].node_tree.links.new
    coord=n.new('ShaderNodeTexCoord');tex=n.new('ShaderNodeTexNoise')
    tex.inputs['Scale'].default_value=1.33;tex.inputs['Detail'].default_value=6.2
    bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.67;bump.inputs['Distance'].default_value=.15
    l(coord.outputs['Object'],tex.inputs['Vector']);l(tex.outputs['Fac'],bump.inputs['Height']);l(bump.outputs['Normal'],n.get('Principled BSDF').inputs['Normal'])
    parts={k:([],[]) for k in mat}
    def box(m,x,y,z,w,d,h):st._box_faces(parts[m],(x,y+640,z),(w,d,h))
    def girder(m,a,b,width):
        a=np.array(a);b=np.array(b);u=b-a;u=u/np.linalg.norm(u)
        t=np.cross(u,[.1,.82,.33]);t/=np.linalg.norm(t);v=np.cross(t,u)
        verts,faces=parts[m];idx=len(verts)
        for p in (a,b):
            for i,j in [(1,1),(-1,1),(-1,-1),(1,-1)]:verts.append(tuple(p+(i*t+j*v)*width*.5+[0,640,0]))
        for j in range(4):faces.append((idx+j,idx+(j+1)%4,idx+4+(j+1)%4,idx+4+j))
    box('sea',797,0,-3.7,2050,2000,.22)
    box('asphalt',851,0,-2.4,980,24,4.8)
    for x in np.arange(376,1250,6.4):
        for side in (-1,1):
            box('curb',x,side*10.32,.116,6.357,3.36,.232)
            box('white',x,side*8.04,.004,6.38,.154,.008)
            box('iron',x,side*11.4,.73,.112,.128,1.26)
            for z in [.55,.88,1.36]:box('iron',x,side*11.4,z,6.418,.055,.046)
            for t in [-2.4,-.8,.8,2.4]:box('yellow' if t>0 else 'channel',x+t,side*8.624,.128,1.57,.09,.24)
        box('white',x,0,.005,2.6,.158,.01)
    for x in np.arange(411,1275,38.4):
        for side in (-1,1):
            y=side*9.8
            box('iron',x,y,4.75,.166,.166,9.5)
            girder('iron',(x,y,8.93),(x,side*8.,9.68),.128)
            box('channel',x,side*7.78,9.64,.42,1.05,.21)
            box('tungsten',x,side*7.78,9.51,.345,.86,.061)
            box('walk',x,y,.53,.668,.668,1.06)
    if os.getenv("WEAR"):saltwear.details(box,girder)
    def freight(x,y,z,color,l=12.18):
        box(color,x,y,z+1.28,l,2.44,2.54)
        if abs(y)==16 and os.getenv("WEAR"):saltwear.side(box,x,y,z,l)
        for a in (-1,1):
            box('channel',x,y,z+1.27+a*1.244,l+.025,2.46,.065)
            for d in [-.92,-.11,.11,.92]:box('iron',x+a*l*.501,y+d,z+1.277,.034,.051,2.28)
            if abs(y)<32:
                for dx in np.arange(-l/2+.2,l/2,.247):box(color,x+dx,y+1.22*a,z+1.28,.079,.074,2.411)
    for start,stop,side in [(387,742,-1),(429,786,1),(1010,1255,-1),(1090,1275,1)]:
        length=stop-start
        box('walk',(start+stop)*.5,side*38,-2.5,length,52,4.95)
        for x in np.arange(start+7,stop-6,12.64):
            for y in (16,18.77,34,36.77,48.3):
                for k in range(rng.integers(1,5)):freight(x,side*y,k*2.62,rng.integers(0,6))
    for x in (452,538,628,704,783,948,1052,1160,1220):
        for i in (-1,1):
            y=10.27*i
            box('channel',x,y,.778,7.77,1.56,1.56)
            for j in (-1,1):
                girder('safety',(x+3.22*j,y,1.24),(x+1.7*j,y,17.4),.904)
                box('safety',x+1.7*j,1.71,17.2,1.14,45.,1.98)
                box('channel',x+1.7*j,1.71,16.13,.81,45.1,.18)
                girder('safety',(x+1.7*j,y,17.63),(x+1.7*j,y,25.5),.46)
                for t in (-.39,.39):girder('iron',(x+1.7*j+t,y,25.5),(x+1.7*j+t,-y*1.55,18.24),.047)
                box('beacon',x+1.7*j,y,25.77,.215,.215,.417)
            for h in (4.,8.,13.,17.,25.4):box('safety',x,y,h,5.13,.55,.55)
        box('bridge',x,6.,15.66,5.98,3.61,1.99)
        for v in [-1.,1.]:girder('channel',(x+v,6.,15.),(x+v,6.,10.1),.042)
        box('safety',x,6.,10.,2.96,2.7,.38)
    for x,y in [(890,-61),(1080,99),(625,98),(785,-134)]:
        box('channel',x,y,-.5,167,24.87,7.8)
        box(0,x,y,-2.78,167.6,25.1,1.52)
        box('white',x-66,y,9.,13.3,19.6,12.6)
        for h in np.arange(7.,16.,2.66):box('channel',x-66,y,h,13.44,19.8,.7)
        for d in np.arange(-41.,75.,12.61):
            for yy in np.arange(-9.6,10.,2.68):
                for j in range(rng.integers(1,5)):freight(x+d,y+yy,3.47+2.6*j,rng.integers(0,6))
    for i in range(0 if os.getenv('BASIN') else 260):
        box(4,rng.uniform(1180,1550),rng.uniform(-430,410),8.,rng.uniform(12,42),rng.uniform(15,44),rng.uniform(18.,99.))
    for k,(v,f) in parts.items():
        if v:st._mesh_object('Port '+str(k),v,f,mat[k],c)
def install():
    from stage import kerb,traffic,powder
    from street import street
    from impact import stage
    street.build=dock
    kerb.dress=lambda:None
    traffic.install=stage.build=powder.install=lambda *args:None
hero=camera
