"""Measure decoded paired raw streams against projected contacts and image background."""
from pathlib import Path
import cv2 as cv, numpy as np, json, hashlib, sys
D=Path(__file__).resolve().parents[1]
F=D.parent
W=F/'world4'
cv.setNumThreads(1)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def tracking_regions():
    cam=np.load(F.parent/'2026-12-23-rebar/evidence/camera.npz')
    clips=['100','090']
    rows=[]
    for n in clips:
        ids=np.load(W/'controls'/f'geometry-{n}.npz')['ids']
        fields=np.array([cv.resize(c,(832,386),interpolation=cv.INTER_NEAREST) for c in ids])
        touch=np.genfromtxt(F/'substeps/evidence'/f'contacts-roof-{n}.csv',delimiter=',',names=True).reshape(480,4)
        rows.append((fields,touch))
    for i in range(120):
        car=np.zeros((386,832),'u1');objects=car.copy();contact=car.copy()
        k=i*4
        K=cam['K'][k]; R=cam['rotation'][k];trans=cam['translation'][k]
        for ids,loads in rows:
            objects[ids[i]!=0]=1
            car[ids[i]==1]=1
            window=loads[k:k+4].ravel()
            for q in window[window['force']>0]:
                X=R @ np.array([q['x'],q['y'],q['z']])+trans
                if X[2]<=0:continue
                xy=(K@X)[:2]/X[2]*np.array([832/1344,386/624])
                cv.ellipse(contact,tuple(np.rint(xy).astype(int)),(26,16),0,0,360,1,-1)
        background=cv.dilate(objects,np.ones((99,99),'u1'))==0
        background[:12]=False; background[-12:]=False
        yield contact>0,(car>0)&(contact==0),background

def flow(a,b,car):
    g,h=[cv.cvtColor(x,cv.COLOR_BGR2GRAY) for x in (a,b)]
    m=cv.erode(car.astype(np.uint8),np.ones((9,9),'u1'))
    x=cv.goodFeaturesToTrack(g,150,.012,5,mask=m,blockSize=5)
    if x is None:return None
    args=dict(winSize=(21,21),maxLevel=3)
    y,ok,err=cv.calcOpticalFlowPyrLK(g,h,x,None,**args)
    r,rev,_=cv.calcOpticalFlowPyrLK(h,g,y,None,**args)
    passed=((ok>0)&(rev>0)&(err<25)&(np.linalg.norm(x-r,axis=2)<1.2)).reshape(-1)
    if passed.sum()<8:return None
    return [int(passed.sum()),*np.round(np.median((y-x).reshape(-1,2)[passed],axis=0).astype(float),3).tolist()]

def measure(p,q,regions):
    streams=[cv.VideoCapture(str(x)) for x in (p,q)]
    assert all(int(x.get(7))==129 for x in streams)
    rows=[]
    for i,(contact,car,bg) in enumerate(regions):
        a,b=[s.read()[1][47:433] for s in streams]
        err=cv.absdiff(a,b).mean(2)
        def avg(mask):return round(float(err[mask].mean()),5) if mask.any() else None
        rows.append(dict(frame=i,changed_pixels=int(np.count_nonzero(err)),full=round(float(err.mean()),6),
            contact=avg(contact),contact_pixels=int(contact.sum()),other_car=avg(car),background=avg(bg),
            car_flow=flow(a,b,car)))
    for s in streams:s.release()
    windows={}
    for name,u,v in [('pre',0,49),('landing',49,68),('slide',68,120),('all',0,120)]:
        frames=rows[u:v];stats={}
        for k in ('full','contact','other_car','background'):
            values=[r[k] for r in frames if r[k] is not None]
            stats[k]=round(float(np.mean(values)),5) if values else None
        x=[abs(r['car_flow'][1]) for r in frames if r['car_flow']]
        stats.update(visible_contact_intervals=sum(r['contact_pixels']>0 for r in frames),
                 flow_valid=len(x),median_abs_dx=round(float(np.median(x)),3) if x else None)
        windows[name]=stats
    return dict(sha=[sha(p),sha(q)],first_changed=next((r['frame']for r in rows if r['changed_pixels']),None),windows=windows,frames=rows)

def main():
    regions=list(tracking_regions())
    for name in sys.argv[1:]:
        if name=='inputs':
            pairs=[(n,D/'inputs'/f'{n}-100.mp4',D/'inputs'/f'{n}-090.mp4') for n in ('legacy','lossless')]
        else:
            pairs=[(title,D/'runs'/f'{name}-{a}.mp4',D/'runs'/f'{name}-{b}.mp4') for title,a,b in [
                   ('repeat100','100-a','100-b'),('repeat090','090-a','090-b'),('force-a','100-a','090-a'),('force-b','100-b','090-b')]]
        out={}
        for title,p,q in pairs:
            z=measure(p,q,regions);out[title]=z
            print(name,title,z['first_changed'],z['windows']['all'],flush=True)
        (D/(name+'-measurements.json')).write_text(json.dumps(out,indent=1)+'\n')
if __name__=='__main__':main()
