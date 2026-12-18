"""A separate port approach with a riveted green railway overhead."""
import numpy as np,math
def yard():
    from stage import load
    from street import street
    import bpy
    d=bpy.data.collections.new('Railway to cargo pier');bpy.context.scene.collection.children.link(d)
    mats=[load.steel(k,c,r,m,True,e) for k,c,r,m,e in [
        ('Old viaduct',(.035,.098,.079),.38,.54,0),('Heavy plate',(.067,.096,.11),.37,.66,0),
        ('Edge stripe',(.58,.29,.052),.44,.25,0),('Port lamps',(.9,.044,.02),.27,.36,8),
        ('Sleeper',(.115,.087,.071),.66,.06,0),('Warm led',(.94,.52,.16),.33,.24,4)]]
    parts=[([],[]) for m in mats]
    def b(i,x,y,z,a,c,h):street._box_faces(parts[i],(x,y,z),(a,c,h))
    throat=__import__('os').getenv('OPEN_SPAN')
    for y0,y1 in ([(7,72),(183,286)] if throat else [(7,134),(165,286)]):
        length=y1-y0;mid=(y1+y0)*.5
        for x in (-9.32,9.32):
            for dz in (6.15,7.75):b(0,x,mid,dz,.48,length,.16)
            b(0,x,mid,6.95,.16,length,1.61)
            b(0,x,mid,8.86,.09,length,.095)
            for y in np.arange(y0,y1,2.4):
                b(0,x,y,7.4,.37,.14,3.05)
                b(1,x,y,6.09,.7,.49,.055)
            for y in np.arange(y0+4,y1,18.8):
                b(0,x,y,3.09,.37,.66,6.18)
                for xx in (x-.245,x+.245):b(0,xx,y,3.09,.13,.86,6.18)
                b(1,x,y,.39,.88,.98,.78)
                for zz in (.25,.51,.77,4.8,5.31,5.75):b(2 if zz<1 else 1,x,y,zz,.95,1.01,.08)
                b(0,0,y,6.41,19.6,.67,.77)
                b(0,0,y,5.99,19.9,.82,.097)
                for x2 in (-4,4):b(5,x2,y,5.91,1.3,.18,.055)
                for x2 in (-.33,.33):b(3,x2,y-.37,6.46,.27,.086,.26)
                for k in range(1,8):
                    b(0,x-math.copysign(k*.175,x),y,6.-k*.085,.24,.53,max(.12,1.44-k*.18))
        for x in (-3.4,-1.85,1.85,3.4):b(1,x,mid,7.48,.16,length,.23)
        for x in (-2.6,2.6):
            for y in np.arange(y0,y1,.68):b(4,x,y,7.22,3.6,.23,.25)
        for x in (-3.85,-1.34,1.34,3.85):b(0,x,mid,6.95,.22,length,.43)
    for i,m in enumerate(mats):street._mesh_object('Dock steel '+str(i),*parts[i],m,d)
def shot(s,t,ev):
    j=int(np.clip(round(t*120),0,len(s)-1));g,b,v=s[j,:3,:2]
    c=.245*g+.245*b+.51*v
    def look(offset,z,at,h,f,r=0.):
        return np.r_[c+offset,z],np.r_[at,h],f,r
    if t<2.8:
        return look([1.35-1.1*t,-15.15+.78*t],3.75+.47*t,c,1.25,22.4,.31)
    if t<6:
        return look([6.-1.3*(t-3),-10.6],1.01+.35*(t-3),v,1.31,24.6,-1.3)
    if t<11.3:
        return look([.44+1.88*(t-9.3),20.2-.56*(t-9.3)],1.15+.1*(t-9.3),.46*g+.54*b,1.2,32.4,-.4)
    return look([-19.,-5.2],4.,c,1.35,27.1)
