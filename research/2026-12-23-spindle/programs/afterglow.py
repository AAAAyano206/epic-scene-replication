"""Compare a light-matched panel with and without ageing ejected sparks."""
import numpy as np,cv2 as cv,json,subprocess as sp
import finish as m
from finish import pr,skin,D,a
from measure import module,measure
cv.setNumThreads(1)
O=D/'outputs'
def matched(t,x,ref):
    locked=m.repair(t,x,ref)
    if t<22 or t>43:return x
    # Match the surrounding low band before restoring fixed creases.
    # Soften the insert along the measured direction of motion, not the frame.
    delta=locked.astype('f')-x
    low=cv.GaussianBlur(delta,(0,0),7.)
    delta-=.78*low
    shift=(m.lines[t].mean(0)-m.lines[t-1].mean(0)) if t>=26 else np.float32([3.,-3.])
    crisp=locked.astype('f')-.78*low
    soft=crisp*.4
    for weight in [-.095,.095,-.19,.19]:
        M=np.float32([[1,0,shift[0]*weight],[0,1,shift[1]*weight]])
        soft+=.15*cv.warpAffine(crisp,M,(1344,624),borderMode=cv.BORDER_REFLECT_101)
    alpha=cv.GaussianBlur(np.clip(np.max(abs(delta),axis=2)/14,0,1),(0,0),4)
    return np.clip(x+delta+(soft-crisp)*alpha[:,:,None]+.5,0,255).astype('u1')
def ember(t,f,history):
    # Faint particles emitted in earlier shutters travel with the road.
    # A past spark can coast briefly, but cannot light up its old seat again.
    if t<41:return f
    light=np.zeros((624,1344,3),'f')
    for event in history:
        dt=t-event['frame']
        if dt not in (1,2,3):continue
        x,y=event['point']
        rng=np.random.default_rng(4701+event['frame']*4+event['pillar'])
        count=round((1-np.exp(-event['normal_N']/8100))*event['speed']*1.3)
        for j in range(count):
            velocity=rng.uniform(16,55)*event['speed']/13
            drag=velocity*dt**.88
            lift=rng.uniform(3,16)*dt*(1.-dt/3.6)
            u=x-drag;v=y+drag*((y-195)/(1460-x)+rng.uniform(-.1,.1))-lift
            length=velocity*.32
            color=(np.float32([38,133,245])*np.exp(-dt*.77)*rng.uniform(.49,1.12)).tolist()
            cv.line(light,(round(u),round(v)),(round(u-length),round(v+.29*length)),color,1)
    return np.clip(f+cv.GaussianBlur(light,(5,5),.71)+cv.GaussianBlur(light,(13,13),2.1)*.52,0,255).astype('u1')
if __name__=='__main__':
    stats=[]
    ref=m.read(pr.F/'outputs/fold.mp4',31)
    v=cv.VideoCapture(str(O/'passive.mp4'))
    names=('blend','ember')
    pipes=[pr.encode(O/(n+'.mp4')) for n in names]
    for t in range(96):
        ok,f=v.read();assert ok
        x=m.elastic(t,m.relight(t,matched(t,f,ref),stats))
        pipes[0].stdin.write(x.tobytes())
        pipes[1].stdin.write(ember(t,x,stats).tobytes())
    v.release()
    for p in pipes:p.stdin.close();assert p.wait()==0
    assert stats==json.loads((D/'evidence/track-active.json').read_text())
    checker=module(pr.C/'programs/screen.py');checker.O=O
    report={}
    for n in names:
        checker.slow(n);measure(n)
        raw,slow=[checker.inspect(O/(n+end+'.mp4')) for end in ('','-slow')]
        assert raw['decoded']==slow['decoded']
        report[n]=[raw,slow]
    (D/'evidence/ember-audit.json').write_text(json.dumps(report,indent=1)+'\n')
