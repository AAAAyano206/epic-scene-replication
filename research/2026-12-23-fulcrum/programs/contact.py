"""Condition the original moving take using a projected, depth-weighted roof cage."""
from pathlib import Path
import cv2 as cv,numpy as np
from support import solve,camera,D
cv.setNumThreads(1)
states=solve()
# Projected lower roof seam from the shape of the car. The points are in pixels,
# not 3D ground truth. The seam is progressively hidden by the trunk.
keys=[39,40,41,42,43,44,46,48,52,56,60,64,68,72,76,80,84,88,92,95]
edge=[(737,500),(734,510),(685,521),(626,525),(601,530),(578,524),(566,518),(567,515),(570,504),(590,491),(620,480),(655,469),(680,461),(700,454),(729,449),(759,445),(794,439),(838,429),(869,420),(892,415)]
def anchor(i):return np.array([np.interp(i,keys,q) for q in np.array(edge).T])
def sat(x):return np.clip(x,0,1)
def ease(x):
    x=sat(x);return x*x*(3-2*x)
def track(i):
    n=i*5-195
    r=states[n]
    # Integrate the shutter interval, avoiding single-tick contact flashes.
    force=states[max(n-2,0):n+3,12:16].mean(0)
    heave,roll,pitch=r[2:5]
    p=r[8:12]
    s=float(camera[i]['foreground_scale'])
    ramp=ease((i-39)/3)
    hidden=1-.72*ease((i-55)/26)
    # Residual closure of the aperture from the pillars. Exclude the already
    # visible global roll. Heave/pitch variations act on the sprung body together.
    close=170*s*p.mean()*hidden
    rock=roll*ramp*.84
    up=s*ramp*(heave-p.mean()-.56*pitch)*128
    return s,close,rock,up,force
def source(i,s):
    x,y=anchor(i)
    # near/far and rear/forward projected contact patches, in the same order
    # as the yielding supports. At first touch only the rolling-side lip is down.
    start=ease((i-39)/5)
    return np.array([(x+u*s*start,y+v*s*start) for u,v in [(-47,1),(37,-1),(24,-2),(104,-7)]])
def erase(a,x,y,s,i):
    # Remove the earlier luminous streak, retaining wet-pavement luminance.
    y0=int(y-65*s);left=max(0,int(x-550*s));right=min(1344,int(x+175*s))
    z=a[y0:,left:right].astype('f')
    Y,X=np.mgrid[y0:624,left:right].astype('f')
    b,g,r=cv.split(z)
    m=ease((r-b-3)/19)*ease((Y-y+65*s)/(25*s))*ease((x+168*s-X)/(33*s))
    m=np.maximum(m,ease((r-120)/90)*ease((Y-y+16)/10)*ease((x+139*s-X)/(40*s)))
    m=cv.GaussianBlur(cv.dilate(m,np.ones((9,11),'u1')),(0,0),3.4)
    # Neutralize white cores as well. Sample the wet surface lower down,
    # attenuated in the shadow under the wreck.
    # Prevent the rear lamp, body pinstripe and hot red brake reflection
    # from being interpreted as a friction spark.
    zone=ease((Y-y+np.interp(i,[40,46,54,62,70,95],[11,60,48,33,14,10]))/9)
    rear=ease((X-x+255*s)/72)
    zone*=np.maximum(rear,ease((Y-y+4)/13))
    m*=zone*(1-ease((r-1.65*g-19)/28)*ease((y-Y-19)/21))
    sy=Y+44+6*np.sin(X*.046+Y*.019)
    sx=X+112+np.minimum(60,(624-Y)*.33)
    wet=cv.remap(a,sx.astype('f'),np.minimum(623,sy).astype('f'),cv.INTER_LINEAR).astype('f')
    # Keep shadow and optical texture without copying an orange patch.
    wet=cv.GaussianBlur(wet,(7,7),1.45)
    shade=.21+.55*ease((Y-y+21+.032*(X-x))/37)
    target=wet*shade[:,:,None]
    a[y0:,left:right]=np.clip(z+(target-z)*m[:,:,None],0,255).astype('u1')
def transfer(i,frame,strength=1.):
    s,close,roll,up,force=track(i)
    x,y=anchor(i);a=frame.copy()
    if i>=40:erase(a,x,y,s,i)
    if i<40 or strength==0:return a
    # Dimensionless coordinates in a moving envelope. The upper deck follows
    # rigid pose. A short band between the sill and roof edge takes the strain.
    l=max(0,int(x-495*s));r=min(1344,int(x+476*s));t=int(y-427*s);b=min(624,int(y+48*s))
    Y,X=np.mgrid[t:b,l:r].astype('f')
    u=(X-x)/s;h=(y-Y)/s
    shoulder=ease((u-85)/222)
    height=h-shoulder*95
    win=ease((u+482)/128)*ease((456-u)/105)*ease((377-h)/108)*ease((h+23)/25)
    # The roof edge remains pinned while the door sill moves down. Vertical
    # fibres above the aperture may buckle locally, the rear lamp is kept rigid.
    strain=ease((height-2)/70)
    roll_displacement=np.clip(u,-245,200)*s*roll
    dy=(close+up+roll_displacement)*strain
    dx=(h-140)*s*roll*strain
    pillar=np.exp(-((u-184)/68)**2)*np.sin(np.pi*sat(height/92))
    dx+=pillar*close*.29
    mag=strength*win
    a[t:b,l:r]=cv.remap(a,X-mag*dx,Y-mag*dy,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    return a
def sparks(i,frame,strength=1.):
    s,close,roll,up,force=track(i)
    points=source(i,s);velocity=camera[i]['body_mps']
    rng=np.random.default_rng(5601+i)
    # Scatter in the tangent plane, expose through a short shutter, attenuate
    # the far patches hidden behind the near edge, modulate heat by F*v.
    lamp=np.zeros((624,1344,3),'f')
    glow=np.zeros((624,1344,3),'f')
    records=[]
    for j,((x,y),f) in enumerate(zip(points,force)):
        ratio=velocity/14
        duty=(1-np.exp(-f/8100))*ratio**.56
        vis=[.72,1.,.33,.48][j]
        power=duty*vis*strength
        rec=[i,j,float(x),float(y),float(f),float(power),0]
        records.append(rec)
        if f<500 or power<.042:continue
        num=rng.poisson(27*power)
        rec[-1]=num
        if not num:continue
        px,py=round(x),round(y)
        cv.ellipse(glow,(px,py),(max(2,round(15*s)),2),-8,0,360,(65*power,154*power,265*power),-1)
        for k in range(num):
            age=rng.random()**1.48
            length=(46+175*rng.random())*s*ratio**.83
            ox=x+rng.normal(0,5.4*s);oy=y+rng.normal(0,.95)
            m=(y-197)/(1450-x)+rng.normal(0,.105)
            elev=rng.uniform(0,27)*s
            def point(u):
                return (round(ox-u*length),round(oy+u*length*m-elev*(u*2.2-2.5*u*u)))
            p=point(age);q=point(max(0,age-rng.uniform(.028,.19)))
            val=(1-age*.84)*rng.uniform(138,345)*min(1,power*2.1)
            cv.line(lamp,p,q,(val*.29,val*.69,val),1)
    # Short amber reflection on wet pavement, no constant jet or flare.
    a=frame.astype('f')
    a+=cv.GaussianBlur(lamp,(5,5),.62)+cv.GaussianBlur(lamp,(11,11),2)*.67
    a+=cv.GaussianBlur(glow,(9,9),1.4)*.86+cv.GaussianBlur(glow,(39,29),6)*1.34
    a+=cv.GaussianBlur(lamp,(39,39),7)*1.55
    return np.clip(a,0,255).astype('u1'),records
