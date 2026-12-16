"""Body-fixed secondary geometry. Inherit the same deforming cage as the painted body."""
import numpy as np
from math import sin,cos,pi
from harbour import Geometry

def accessories():
    g=Geometry()
    # Wraparound corners and the lower flange at each front wheel opening.
    def plate(c,sz,mat=10):g.box(c,sz,(.08,.09,.092),mat)
    def beam(p,q,w,mat=11,t=None):g.line(p,q,w,(.21,.22,.23),mat,t)
    for s in [-1.,1.]:
        plate((s*.895,2.107,.449),(.28,.372,.185))
        plate((s*.891,2.156,.452),(.29,.234,.063),11)
        plate((s*.866,2.111,.579),(.3,.328,.084),0)
        plate((s*1.012,1.961,.445),(.071,.242,.197))
        plate((s*1.006,1.958,.589),(.076,.281,.096),0)
        plate((s*1.015,1.038,.462),(.069,.187,.169))
        plate((s*.989,.032,.34),(.111,2.146,.086),11)
        plate((s*.983,.035,.36),(.11,2.142,.067))
        for theta in range(0,180,12):
            a=theta*pi/180;b=(theta+12)*pi/180
            def pt(t):return s*1.025,1.47+.45*cos(t),.37+.45*sin(t)
            beam(pt(a),pt(b),.051,10,.043)
        # Subframe, drivetrain guard, dampers, axle arms, brake ducting.
        plate((s*.552,.016,.164),(.132,3.452,.139),8)
        for y in [-1.43,1.47]:
            beam((s*.29,y-.24,.194),(s*.83,y,.285),.085,8)
            beam((s*.29,y+.24,.194),(s*.83,y,.285),.085,8)
            beam((s*.662,y,.24),(s*.716,y,.632),.065,11)
        beam((s*.36,1.166,.123),(s*.36,-1.46,.129),.064,11)
        beam((s*.36,-1.46,.129),(s*.588,-1.717,.128),.064,11)
        plate((s*.536,-1.865,.126),(.268,.536,.12),11)
        plate((s*.591,-2.129,.18),(.126,.119,.094))
        for y in (-1.18,.0,1.17):
            plate((s*.36,y,.099),(.102,.043,.042),8)
    for y in [-1.43,1.47]:
        plate((0.,y,.18),(1.32,.135,.127),8)
        plate((0.,y,.131),(.352,.344,.156),8)
    beam((0.,-1.4,.136),(0.,1.42,.136),.113,8)
    plate((0.,.927,.147),(.57,.79,.117),11)
    for j in range(-5,6):plate((.041*j,.906,.089),(.012,.615,.022),8)
    plate((0.,-.64,.173),(.571,.38,.132),8)
    for x in (-.251,.251):plate((x,-.64,.106),(.038,.4,.042),11)
    return g.finish()

def trim_faces():
    """A thin bent trim channel and faceted lamp core in each flying proxy's own coordinates."""
    ring=np.array([[-.89,-.34],[-.51,-.51],[.33,-.35],[.76,-.09],[.77,.36],[.36,.45],[-.65,.27],[-.87,.04]])
    shapes=[]
    for j in range(6):
        mesh=[]
        def section(u):
            if j in (3,4):
                p=ring*(.36 if j==4 else .57)
                return np.column_stack([p[:,0]+.28*(u*u-.5),np.full(8,u*.95),p[:,1]+u*.11+.21*np.sin(u*3.11)])
            elif j==2:
                return np.column_stack([np.full(8,u*.95),ring[:,0]*(1.-.45*u*u),ring[:,1]+.30*u*u-.2])
            else:
                phi=np.arange(8)*np.pi/4
                return np.column_stack([.76*np.sin(phi)*(1.-.41*u*u),np.full(8,.69*u),.85*np.cos(phi)*(1.-.41*u*u)])
        a=section(-1.)
        for u in [-.33,.39,1.]:
            b=section(u)
            for k in range(8):
                h=(k+1)%8
                mesh.extend([[a[k],a[h],b[h]],[a[k],b[h],b[k]]])
            a=b
        shapes.append(mesh)
    return np.array(shapes,dtype='f')

TRIM=trim_faces()
def panels(dm,i):
    active=dm['component_state'][i]==2
    proxy=dm['component_vertices_world'][i,active]
    if not active.any():return np.empty((0,3,3),'f')
    centre=proxy.mean(axis=1)
    basis=.5*(proxy[:,[4,2,1]]-proxy[:,0:1])
    triangles=np.einsum('ntij,njk->ntik',TRIM[active],basis)+centre[:,None,None,:]
    return triangles.reshape(-1,3,3)
