"""Body-fixed secondary geometry. Inherit the same deforming cage as the painted body."""
import numpy as np
from math import sin,cos,pi
from harbour import Geometry

def accessories():
    """Ribbed polymer front quarter protectors, including the contact edge."""
    g=Geometry()
    for side in [-1.,1.]:
        rubber=(.07,.072,.075);metal=(.38,.41,.43)
        def ring(t,u):
            th=t*pi/68.
            ph=u*pi/12.
            radius=.466-.034*cos(ph)
            w=.994+.084*sin(ph)
            return (side*w,1.47+radius*cos(th),.369+radius*sin(th))
        for t in range(68):
            for k in range(12):
                g.quad([ring(t,k),ring(t+1,k),ring(t+1,k+1),ring(t,k+1)],rubber,10 if k!=3 else 11)
        # Extruded lower bumper with a rolled return rather than a planar collision proxy.
        for z,h,w,d,material in [(.436,.145,1.068,.084,10),(.531,.043,1.046,.061,11),(.345,.049,1.051,.072,10)]:
            def point(t,k):
                phi=(k/12-.5)*pi
                angle=t/28*pi*.5
                return (side*(w-d+(d-.009+.009*cos(phi))*cos(angle)),1.92+.246*sin(angle),z+.5*h*sin(phi))
            for j in range(28):
                for k in range(12):
                    g.quad([point(j,k),point(j+1,k),point(j+1,k+1),point(j,k+1)],rubber,material)
            g.box((side*(w-.060),2.168,z),(.12,.064,h),rubber,material)
    # The photographed shell has a raised fender and a separate bonnet. Close both returns.
    paint=(.015,.021,.024)
    black=(.065,.069,.072)
    def strip(a,b,tag=0):
        for i in range(len(a)-1):
            g.quad([a[i],a[i+1],b[i+1],b[i]],paint,tag)
    for side in (-1.,1.):
        # A pillar closes the reveal between the compound front glass and quarter light.
        a=[];b=[];c=[]
        for t in np.linspace(0.,1.,13):
            a.append((side*(.771-.064*t),.734-.224*t,1.154+t*.669))
            b.append((side*(.985-.024*t),.684-.046*t,1.154+t*.669))
            c.append((side*(.934-.035*t),.530-.012*t,1.154+t*.669))
        strip(a,b);strip(b,c,10)
        g.line(a[0],a[-1],.021,black,10)
        g.line(b[0],b[-1],.022,black,10)
        g.box((side*.946,-.600,1.816),(.08,2.59,.082),paint,0)
        g.box((side*.906,-1.912,1.484),(.109,.146,.644),paint,0)
        # Return lip, short horizontal vents, real mechanical handles and hinges.
        for h in (1.025,1.048,1.071):
            g.box((side*1.012,.892,h),(.016,.146,.012),black,10)
        for y in (-.01,-1.071):
            g.box((side*1.016,y,1.061),(.033,.213,.056),black,10)
            g.line((side*1.042,y-.071,1.071),(side*1.042,y+.073,1.071),.023,black,11)
        for y in (.664,-.183):
            for z in (.613,1.025):
                g.box((side*1.008,y,z),(.027,.078,.042),paint,0)
                g.box((side*1.022,y,z),(.017,.026,.063),black,11)
        g.box((side*.914,2.245,.749),(.156,.073,.59),paint,0)
        g.box((side*.777,2.245,.584),(.226,.115,.208),paint,0)
        # The seal bridges the difference between the glass and the interior cap.
        for first,last in [(-1.18,-.20),(-.10,.60)]:
            mid=(first+last)*.5
            g.box((side*.909,mid,1.167),(.101,last-first+.025,.134),black,10)
            g.box((side*.924,mid,1.221),(.084,last-first+.02,.025),rubber,10)
            for edge in (first,last):
                g.box((side*.91,edge,1.483),(.067,.038,.538),black,10)
        # Mirror arm must grow from the forward door corner, not from the pane.
        g.line((side*.91,.545,1.195),(side*1.064,.433,1.322),.047,black,10)
        g.line((side*.963,.526,1.174),(side*1.05,.432,1.289),.03,black,10)
        for idx in range(32):
            def shell(t,y,scale):
                r=t*pi/16
                return side*(1.071+.102*scale*np.sign(cos(r))*abs(cos(r))**.59),y,1.334+.069*scale*np.sign(sin(r))*abs(sin(r))**.67
            for ya,yb,ra,rb in [(.371,.384,.91,1.),(.384,.439,1.,.92),(.439,.477,.92,.10)]:
                g.quad([shell(idx,ya,ra),shell(idx+1,ya,ra),shell(idx+1,yb,rb),shell(idx,yb,rb)],paint,0)
            g.quad([shell(idx,.37,.93),shell(idx+1,.37,.93),shell(idx+1,.37,.005),shell(idx,.37,.005)],black,2)
        # Dished light bucket remains after the optical unit detaches.
        for k in range(36):
            def pt(phi,r,y):return (side*(.647+r*cos(phi)),y,.854+r*sin(phi))
            u=k*pi/18.;v=(k+1)*pi/18.
            g.quad([pt(u,.193,2.318),pt(v,.193,2.318),pt(v,.154,2.326),pt(u,.154,2.326)],black,10)
            g.quad([pt(u,.151,2.307),pt(v,.151,2.307),pt(v,.063,2.298),pt(u,.063,2.298)],black,11)
    # Smooth bounded strips cover the former gap from z=0.98 to the top edge of the fenders.
    xs=sorted(set(np.round(np.r_[np.linspace(-1.005,1.005,67),-.91,-.907,-.258,-.042,.042,.258,.907,.91],6)))
    def row(y):
        u=(y-.70)/1.596
        def p(x):
            q=abs(x)
            height=1.187-.085*u-.014*u*u-.028*q*q
            height+=.029*np.exp(-((q-.741)/.092)**2)-.024*np.exp(-((q-.813)/.009)**2)
            return x,y,height
        return [p(x) for x in xs]
    a=row(.70)
    for y in np.linspace(.71,2.296,27):
        b=row(y)
        for i in range(len(xs)-1):
            centre=.5*abs(xs[i]+xs[i+1])
            tag=1 if .042<centre<.258 else 0
            g.quad([a[i],a[i+1],b[i+1],b[i]],paint,tag)
        for j in (0,-1):
            v=a[j];w=b[j]
            g.quad([v,w,(w[0],w[1],.92),(v[0],v[1],.92)],paint,0)
        a=b
    strip(a,[(x,y,.972)for x,y,z in a])
    g.box((0.,2.268,.983),(1.67,.052,.065),black,10)
    for side in (-1,1):
        for i in range(5):
            y=.815+i*.031
            g.box((side*.507,y,1.196-(y-.70)*.054),(.308,.013,.011),black,10)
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
