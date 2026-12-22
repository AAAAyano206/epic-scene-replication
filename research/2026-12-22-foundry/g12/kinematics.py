"""Compare instantaneous apparent motion. Not a speedometer or a contact-force sensor."""
from pathlib import Path
import sys,hashlib,json,numpy as np,cv2 as cv
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
K=D.parent/'2026-12-22-keelson'
sys.path.insert(0,str(D/'worker'))
from measure import flow_at
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def calculate(stage,root,names):
    phase=np.genfromtxt(K/'evidence/phase.csv',delimiter=',',names=True)[:96]
    mp=np.loadtxt(K/'inputs/marks.csv',delimiter=',',skiprows=1)
    tracks=np.stack([np.interp(np.arange(96),mp[:,0],x) for x in mp.T[1:11]],1).reshape(96,5,2)*3.
    obj={}
    for n in ['light','guide',*names]:
        if n=='light':video=D.parent/'2026-12-22-negative/outputs/final.mp4'
        elif n=='guide':video=K/'inputs/held.mp4'
        else:video=D/stage/f'outputs/{n}.mp4'
        ev=D/('g6' if n in ('light','guide') else stage)/'evidence'
        flowfile=root/(n+'-flow.npz')
        assert read(ev/(n+'-flow.json'))['source_hash']==sha(video)
        flow=np.load(flowfile)['grid'].astype('f')/32
        ind=phase['light_guide_index']
        if n not in ('light','guide'):
            ind=np.genfromtxt(D/'g10/programs/phase.csv',delimiter=',',names=True)['light_guide_index']
        coords=tracks if n=='light' else np.stack([np.interp(ind,np.arange(96),x) for x in tracks.reshape(96,-1).T],axis=1).reshape(96,5,2)
        pos=[]
        rx,ry=np.meshgrid(np.arange(1075,1275,9),np.arange(455,565,10))
        road=np.column_stack((rx.flatten(),ry.flatten())).astype(float)
        for t in range(95):
            dx,dy=np.meshgrid(np.arange(-28,29,7),np.arange(-14,15,7))
            pts=coords[t,0]+np.c_[dx.flatten(),dy.flatten()]
            u=flow_at(flow[t,0],pts)
            keep=np.linalg.norm(u+flow_at(flow[t,1],pts+u),axis=1)<2.5
            v=flow_at(flow[t,0],road)
            mask=np.linalg.norm(v+flow_at(flow[t,1],road+v),axis=1)<2.5
            relative=None
            if mask.sum()>=50 and keep.sum()>=15:
                relative=float(np.linalg.norm(np.median(v[mask],0)-np.median(u[keep],0)))
            pos.append([t,int(keep.sum()),None if keep.sum()<15 else float(np.median(np.linalg.norm(u[keep],axis=1))),int(mask.sum()),relative])
        def interval(a,b):
            valid=[r[2] for r in pos[a:b] if r[2] is not None]
            rel=[r[4] for r in pos[a:b] if r[4] is not None]
            return dict(relative_count=len(rel),relative_px=float(np.median(rel)) if rel else None,count=len(valid),median_px=float(np.median(valid)) if valid else None)
        obj[n]=dict(flow_sha=sha(flowfile),windows=[interval(*t) for t in [(36,55),(56,75),(75,95)]],series=pos)
        print(n,[(v['count'],round(v['median_px'] or 0,2),round(v['relative_px'] or 0,2)) for v in obj[n]['windows']])
    (D/stage/'evidence/kinematics.json').write_text(json.dumps(obj,indent=1)+'\n')
if __name__=='__main__':calculate(sys.argv[1],Path(sys.argv[2]),sys.argv[3:])
