"""Small free particles in camera-relative road coordinates, with ground impacts."""
import numpy as np,cv2 as cv
def build(path,speed):
    rng=np.random.default_rng(61933)
    out=[[] for _ in range(96)]
    for k in range(1460):
        glass=k<890
        t0=rng.uniform(45,95) if not glass else 45+min(50,rng.exponential(15))
        if t0>=95:continue
        if glass and rng.random()<.17:t0=rng.uniform(57,95)
        car,cam,s=path(t0)
        a=np.interp(t0,[45,56,69,81,95],[549,530,520,566,646])
        b=np.interp(t0,[45,56,69,81,95],[524,516,511,517,509])
        z=cam+1870./((b-197)*s)
        x=1.62*(a-1450)/(b-197)
        V=float(speed[round(5*t0)])
        if glass:
            x+=rng.uniform(-.82,.32)
            z+=rng.uniform(-.09,.12)
            dx=rng.uniform(-2.4,1.3)
            dz=V*rng.uniform(.08,.76)
            dy=rng.uniform(.15,2.28)
            span=rng.uniform(.008,.035) if k%23 else rng.uniform(.055,.101)
        else:
            dx=rng.uniform(-1.9,1.9)
            dz=V*rng.uniform(-.55,.46)
            dy=rng.uniform(.15,1.49)
            span=rng.uniform(.10,.26)
        y=0
        prev=t0
        for j in range(int(t0)+1,96):
            age=(j-t0)/24
            for step in range(5):
                dt=(j-prev)/(5*24)
                x+=dx*dt;z+=dz*dt;y+=dy*dt-.5*9.81*dt*dt;dy-=9.81*dt
                if y<=0:
                    y=0;dy=abs(dy)*.31
                    damp=max(0,1.-6.5*dt/max(.08,np.hypot(dx,dz)))
                    dx*=.77*damp;dz*=.77*damp
            prev=j
            if not glass and age>=span:break
            _,camera,_=path(j)
            Z=z-camera
            if Z<2:break
            sx=1450+x*1154.32/Z
            sy=197+(1.62-y)*1154.32/Z
            if not 1<sx<1342 or not 200<sy<624:continue
            rv=dz-(path(j+.4)[1]-path(j-.4)[1])*30
            ex=sx+((sx-1450)*rv-1154.32*dx)/Z/55.
            ey=sy+((sy-197)*rv+1154.32*dy)/Z/55.
            if glass:
                shade=float(rng.uniform(-.15,.7)) if k%23 else -.62
                out[j].append((True,sx,sy,ex,ey,shade,span*270/Z))
            else:
                out[j].append((False,sx,sy,ex,ey,(1-age/span)**1.35,1))
    return out
def draw(frame,matte,parts):
    layer=np.zeros_like(frame,dtype='f')
    for glass,x,y,a,b,p,w in parts:
        if matte[int(y),int(x)]>.35:continue
        length=max(1,np.hypot(x-a,y-b))
        if glass:
            val=p*145*(1+length*.085)**-.84
            cv.line(layer,(round(a),round(b)),(round(x),round(y)),(val,val,val*.94),max(1,round(w)))
        else:
            val=p*255
            cv.line(layer,(round(a),round(b)),(round(x),round(y)),(val*.25,val*.6,val),1)
    return frame+.9*cv.GaussianBlur(layer,(5,5),.78)+.24*cv.GaussianBlur(layer,(11,11),2.)
