"""Re-apply the material locked to the vehicle after the last neural denoise.

The photographed pixels stay outside the material and point-light masks.
No frame synthesis, retime, or change of shot. Runs on the passive H3 result.
"""
import numpy as np, cv2 as cv, sys, json, csv
from pathlib import Path
import projection as pr,skin
D=pr.D;E=D/'free/evidence'
pr.a=np.genfromtxt(E/'states.csv',delimiter=',',names=True).view(np.recarray)
pr.p=np.genfromtxt(E/'contacts.csv',delimiter=',',names=True).reshape(480,4).view(np.recarray)
a=pr.a
assert np.ptp(a.door[120:])==0 and np.allclose(a.door[155],.1986,atol=.0001)
lines=skin._damage_lines()
def read(p,t):
    v=cv.VideoCapture(str(p))
    v.set(cv.CAP_PROP_POS_FRAMES,t);ok,x=v.read();assert ok;v.release()
    return x
def repair(t,x,ref):
    if t<22 or t>43:return x
    # Limit the support to the visible left panel. Fade when it rolls out.
    line=lines[t] if t>=25 else lines[25]+np.float32([3*(t-25),(25-t)*3])
    w=skin._similarity(lines[31],line)
    # Foreshortening as the damaged panel is first revealed below the vault.
    h=np.interp(t,[22,25,28,31],[.19,.41,.83,1.])
    H=np.eye(3,dtype='f')
    H[1]=[(h-1)*.22,h,(1-h)*(line[:,1]+.22*line[:,0]).mean()]
    w=H@w
    donor=cv.warpPerspective(ref,w,(1344,624),flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
    exposure=cv.GaussianBlur(x.astype('f')-donor.astype('f'),(0,0),17.0)
    albedo=donor.astype('f')+np.clip(exposure,-29,29)*.67
    # Protect tyre and underbody occlusion, including when the donor is dark.
    keep=skin._visibility(x,donor)
    fade=np.interp(t,[21,24,26,38,40,43,44],[0,.65,1,1,.86,.14,0])
    mask=skin._tube(x.shape[:2],line,round(82*h))*keep*fade
    return np.clip(x+(albedo-x)*mask[:,:,None]+.5,0,255).astype('u1')
def relight(t,f,stats):
    if t<39:return f
    s,load,pos=pr.state(t)
    # Neutralise a warm streak left over from the old, earlier first strike.
    x,y=pr.contact.anchor(t)
    out=f.copy()
    xx,yy=int(x),int(y)
    crop=out[yy-25:yy+25,xx-198:xx+128]
    b,g,r=cv.split(crop.astype('f'))
    mask=pr.contact.ease((r-b-8)/23)*pr.contact.ease((r-60)/50)
    mask=cv.GaussianBlur(cv.dilate(mask,np.ones((5,7),'u1')),(0,0),1.3)
    Y,X=np.mgrid[-25:25,-198:128].astype('f')
    mask*=pr.contact.ease((Y+25)/7)*pr.contact.ease((25-Y)/7)*pr.contact.ease((X+198)/22)*pr.contact.ease((128-X)/20)
    sample=out[yy+25:yy+75,xx-198:xx+128].astype('f')
    neutral=np.minimum(crop.astype('f'),.53*cv.GaussianBlur(sample,(7,7),1.5))
    crop[:]=np.clip(crop+(neutral-crop)*mask[:,:,None],0,255).astype('u1')
    for j,(force,centre) in enumerate(zip(load,pos)):
        if force>500:
            stats.append(dict(frame=t,pillar=j,normal_N=float(force),point=centre.tolist(),speed=float(a.vy[t*5])))
    return pr.scrape(t,out)
def elastic(t,f):
    # The incoming image already has the permanent set. Apply the remaining
    # recoverable component using support displacement minus permanent set.
    if t<40:return f
    s,load,pts=pr.state(t)
    x,y=pr.contact.anchor(t)
    l=max(0,int(x-400*s));r=min(1344,int(x+441*s))
    top=max(0,int(y-353*s));bottom=int(y+12)
    Y,X=np.mgrid[top:bottom,l:r].astype('f')
    U=(X-x)/s;V=(y-Y)/s
    ease=pr.contact.ease
    n=5*t
    q=np.array([a['d'+str(j)][n]-a['p'+str(j)][n] for j in range(4)])
    # Shared upper sill. Support pair that is bearing dominates the visible give.
    rear=q[np.argmax(np.abs(q[:2]))];front=q[2+np.argmax(np.abs(q[2:]))]
    mix=ease((U-25)/238)
    response=rear*(1-mix)+front*mix
    weight=ease((U+400)/137)*ease((441-U)/114)*ease((348-V)/128)
    level=V-95*ease((U-28)/278)
    travel=weight*ease((level-2)/58)*response*176*s
    out=f.copy()
    out[top:bottom,l:r]=cv.remap(f,X,Y-travel,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    return out
def main():
    root=D/'outputs'
    ref=read(pr.F/'outputs/fold.mp4',31)
    v=cv.VideoCapture(str(root/'passive.mp4'));assert v.get(7)==96
    writers=[pr.encode(root/(n+'.mp4')) for n in ('bond','track','settle')]
    stats=[]
    for t in range(96):
        ok,x=v.read();assert ok
        base=repair(t,x,ref)
        writers[0].stdin.write(base.tobytes())
        illuminated=relight(t,base,stats)
        writers[1].stdin.write(illuminated.tobytes())
        writers[2].stdin.write(elastic(t,illuminated).tobytes())
    v.release()
    for p in writers:p.stdin.close();assert p.wait()==0
    assert min(e['frame'] for e in stats)==40
    (D/'evidence/track-active.json').write_text(json.dumps(stats,indent=1)+'\n')
if __name__=='__main__':main()
