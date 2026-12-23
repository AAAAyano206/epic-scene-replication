"""Search compact masks on observed parent errors, without seeing any child sample."""
from pathlib import Path
import numpy as np,cv2 as cv,json,sys,hashlib,itertools
D=Path(__file__).resolve().parents[2];Q=D/'g28-guard'
cv.setNumThreads(1)
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def observations(src,cache):
    v=cv.VideoCapture(str(src));assert v.get(7)==96
    c=np.load(D/'evidence/pulse.npz')['impulse'][:,24:-24]
    # Token columns span 32 input pixels. Store no source RGB in the mask.
    zones=np.zeros((107,24,42),'f');body=np.zeros_like(zones);safe=np.zeros_like(zones)
    for i in range(96):
        ok,x=v.read();assert ok
        tag,part,z,coverage=cv.split(cv.imread(str(cache/f'support-{i:03}.png'),-1))
        car=(tag==1).astype('u1')
        def tokens(x):
            return cv.resize(np.pad(x.astype('f'),((72,72),(0,0))),(42,24),interpolation=cv.INTER_AREA)
        body[i]=tokens(car)
        footprint=np.max(c[max(i-1,0):i+1],0)>3
        p=cv.resize(cv.dilate(footprint.astype('u1'),np.ones((29,29),'u1')),(1344,624),interpolation=cv.INTER_NEAREST)
        safe[i]=tokens(p)
        if i<39:continue
        h,s,vv=cv.split(cv.cvtColor(x,cv.COLOR_BGR2HSV))
        hot=(h>=7)&(h<=31)&(s>65)&(vv>=205)&(cv.dilate(car,np.ones((91,91),'u1'))>0)&(p==0)
        n,l,st,center=cv.connectedComponentsWithStats(hot.astype('u1'))
        for k in range(1,n):
            if st[k,4]<8:continue
            xx,yy=map(int,center[k]);zones[i,(yy+72)//32,xx//32]+=st[k,4]
    v.release()
    def compress(x):
        return np.array([x[i*107//32:((i+1)*107+31)//32].max(0) for i in range(32)])
    return [compress(k)for k in (zones,body,safe)]
def build(obs,radius,horizon,threshold):
    measured,car,contact=obs
    impulse=(measured>=threshold).astype('u1')
    a=np.asarray([cv.dilate(f,np.ones((radius*2+1,radius*2+1),'u1')) for f in impulse])
    m=a.copy()
    for j in range(1,horizon+1):
        m[j:]=np.maximum(m[j:],a[:-j]);m[:-j]=np.maximum(m[:-j],a[j:])
    m[:13]=0
    m[contact>0]=0
    m[car<.01]=0
    return m
def costs(obs,zone):
    hot,car,p=obs
    # Minimize lost support, damage to off-target detail and modified time extent independently.
    budget=max(int((car>.01).sum()),1)
    miss=(hot*(1-zone)).sum()/max(float(hot.sum()),1)
    burden=zone.sum()/budget
    coverage=np.array([cv.dilate(f,np.ones((3,3),'u1'))for f in (1-zone).astype('u1')])
    boundary=float((hot*coverage).sum()/max(float(hot.sum()),1))
    return [float(miss),float(burden),boundary,int((p*zone).sum()>0),int(zone[:13].any())]
def main(cache,target=None):
    folder=Q if target is None else target
    def observe(i):return observations(D/'g27-anchor/outputs'/f'anchor-{i}.mp4',cache)
    train=[observe(i) for i in range(3)]
    trials=[]
    for spec in itertools.product((1,2,3),(0,1,2),(12,24,40)):
        arr=np.array([costs(o,build(o,*spec))for o in train])
        worst=arr.max(0)
        if not worst[3:].any() and worst[1]<=.16:
            trials.append(dict(params=spec,worst=worst[:3].tolist(),mean=arr.mean(0)[:3].tolist()))
    assert trials
    def dominates(a,b):
        return all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))
    front=[r for r in trials if not any(dominates(z['mean'],r['mean'])for z in trials)]
    selected=min(front,key=lambda r:(round(r['mean'][0],3),round(r['mean'][2],3),r['worst'][1],r['params']))
    spec=selected['params']
    # Freeze search before running detection on the three new parents.
    e=folder/'evidence'
    (e/'search.json').write_text(json.dumps(dict(development=[0,1,2],grid_size=27,feasible=trials,pareto=front,chosen=selected),indent=1)+'\n')
    zones={};summary=[]
    for i in range(6 if target is None else 3):
        obs=train[i] if i<3 else observe(i)
        mask=build(obs,*spec)
        zone=mask.astype('f')
        zones[str(i)]=zone
        summary.append(dict(index=i,touched=int(mask.sum()),cost=costs(obs,mask),times=np.flatnonzero(zone.any((1,2))).tolist()))
    np.savez_compressed(e/'zones.npz',**zones)
    (e/'coverage.json').write_text(json.dumps(summary,indent=1)+'\n')
    print(spec,summary)
if __name__=='__main__':main(Path(sys.argv[1]))
