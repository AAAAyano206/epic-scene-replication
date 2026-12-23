"""Independent color-position screen, not a fire or spark classifier."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json
D=Path(__file__).resolve().parents[1];E=D/'evidence';cv.setNumThreads(1)
def audit(name,cache):
    cap=cv.VideoCapture(str(D/'outputs'/(name+'.mp4')))
    assert cap.get(7)==96
    active=np.load(E/'pulse.npz')['impulse'][:,24:-24]
    rows=[]
    for i in range(96):
        ok,f=cap.read();assert ok
        if i<39:continue
        tag=cv.imread(str(cache/f'support-{i:03d}.png'),-1)[:,:,0]
        m=cv.dilate((tag==1).astype('u1'),np.ones((91,91),'u1'))>0
        # Projected active footprints include lateral spread and 1 frame of persistence.
        contact=active[i-1:i+1].max(0)>3
        nearby=cv.resize(cv.dilate(contact.astype('u1'),np.ones((29,29),'u1')),(1344,624),interpolation=cv.INTER_NEAREST)>0
        h,s,v=cv.split(cv.cvtColor(f,cv.COLOR_BGR2HSV))
        warm=(h>=7)&(h<=31)&(s>65)&(v>=205)&m
        bad=warm&~nearby
        n,_,stats,xy=cv.connectedComponentsWithStats(bad.astype('u1'))
        j=1+np.argmax(stats[1:,4]) if n>1 else None
        rows.append(dict(frame=i,inside=int((warm&nearby).sum()),outside=int(bad.sum()),
             cluster=int(stats[j,4]) if j else 0,center=xy[j].round(1).tolist() if j else None))
    data=dict(worst=max(rows,key=lambda r:r['cluster']),outside=sum(r['outside']for r in rows),
              inside=sum(r['inside']for r in rows),rows=rows)
    print(name,data['worst'],data['inside'],data['outside'],flush=True)
    (D/'feedback'/(name+'.json')).write_text(json.dumps(data,indent=1)+'\n')
    return data
if __name__=='__main__':
    for name in sys.argv[2:]:audit(name,Path(sys.argv[1]))
