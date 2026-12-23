"""Do new underbody features actually survive? Compare high-frequency innovations with a displaced null."""
from pathlib import Path
import sys,numpy as np,json,cv2 as cv
from score import D,F,write
cv.setNumThreads(1)
def hp(f):
    x=cv.cvtColor(f,cv.COLOR_BGR2GRAY).astype('f')
    return cv.GaussianBlur(x,(3,3),.7)-cv.GaussianBlur(x,(17,17),3.1)
def read_frame(v):
    ok,f=v.read(); assert ok
    return hp(f)
def corr(a,b):
    a=a-a.mean();b=b-b.mean()
    return float(np.dot(a,b)/(np.linalg.norm(a)*np.linalg.norm(b)+1.e-6))
def test(name):
    q=D/F[name]; base=D/'g33-parent'
    masks=np.load(base/'evidence/chassis.npz')['mask']
    paths=[D.parent/'2026-12-23-rebar/outputs/support.mp4',base/'outputs/chassis.mp4']
    results=[]
    for i in range(6):
        v=[cv.VideoCapture(str(f))for f in paths+[base/'outputs'/f'parent-{i}.mp4',q/'outputs'/f'{name}-{i}.mp4']]
        rows=[]
        for t in range(46):
            old,new,a,b=[read_frame(c)for c in v]
            if t<29:continue
            area=cv.dilate(masks[t].astype('u1'),np.ones((5,5),'u1'))>0
            if area.sum()<1000:continue
            delta=new-old
            x=delta[area];y=(b-a)[area]
            nulls=[corr(np.roll(delta,k,axis)[area],y)for k in (-19,19)for axis in (0,1)]
            rows.append(dict(t=t,area=int(area.sum()),change_corr=corr(x,y),null_max=max(nulls),
               alignment_before=corr(new[area],a[area]),alignment_after=corr(new[area],b[area]),
               reference_rms=float(np.sqrt(np.mean(x*x))),response_rms=float(np.sqrt(np.mean(y*y)))))
        for c in v:c.release()
        assert len(rows)>6
        med=lambda k:float(np.median([r[k]for r in rows]))
        results.append(dict(index=i,correlation=med('change_corr'),null=med('null_max'),
           winning_frames=sum(r['change_corr']>r['null_max']for r in rows),
           closer_frames=sum(r['alignment_after']>r['alignment_before']for r in rows),
           reference=med('reference_rms'),response=med('response_rms'),rows=rows))
    write(q/'evidence/trace.json',results)
    print([(r['index'],round(r['correlation'],3),round(r['null'],3),r['winning_frames'],r['closer_frames'])for r in results])
if __name__=='__main__':test(sys.argv[1])
