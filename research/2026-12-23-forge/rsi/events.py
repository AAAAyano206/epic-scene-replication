"""Reproject each pillar's integrated impulse; do not stretch a point peak across an exposure."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
D=Path(__file__).resolve().parents[1];B=D.parent/'2026-12-23-rebar'
sys.path.insert(0,str(B/'programs'))
import boom,lens
from props import p
boom.install()
def maps():
    loads=np.genfromtxt(D/'physics/evidence/roof-loads-1440.csv',delimiter=',',names=True)
    force=np.stack([loads[f'f{k}_N'] for k in range(4)],1)
    J=force.reshape(480,12,4).sum(1)/1440
    maps=np.zeros((107,256,448),'f')
    for tick,row in enumerate(J):
        i=min((tick+2)//5,95)
        for k in np.flatnonzero(row>0):
            q=p[tick,k]
            if q.force<=0:continue
            loc,z=lens.project(np.array([[q.x,q.y,q.z]]),5*i)
            x,y=np.rint(loc[0]/3).astype(int);y+=24
            if z[0]<=0 or not 0<=x<448 or not 0<=y<256:continue
            mask=np.zeros((256,448),'f')
            cv.ellipse(mask,(x,y),(20,10),0,0,360,float(row[k]),-1)
            maps[i]+=cv.GaussianBlur(mask,(19,19),4)
    maps[96:]=maps[95]
    summary={'input':'roof-loads-1440.csv','first_positive_tick':int(np.nonzero(J.sum(1)>0)[0][0]),'first_nonzero_frame':int(np.nonzero(maps.max((1,2))>0)[0][0]),'impulse_Ns':J.sum(0).tolist(),'peak_window_Ns':float(maps.max())}
    assert summary['first_nonzero_frame']==40
    return (255*(1-np.exp(-maps/190))).round().astype('u1'),summary
if __name__=='__main__':
    impulse,stats=maps()
    E=D/'evidence';base=np.load(E/'learned.npz')
    np.savez_compressed(E/'pulse.npz',**dict(base),impulse=impulse)
    (E/'pulse.json').write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)
