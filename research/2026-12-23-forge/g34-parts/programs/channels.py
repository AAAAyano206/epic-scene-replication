"""Build channel weights from camera-visible surfaces, physical contacts and measured non-contact emission."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g28-guard/programs'))
from optimize import observations
cv.setNumThreads(1)
E=D/'g34-parts/evidence'
def pool(x):
    return np.stack([x[i*107//32:((i+1)*107+31)//32].max(0) for i in range(32)])
def down(x):
    return cv.resize(np.pad(x.astype('f'),((72,72),(0,0))),(42,24),interpolation=cv.INTER_AREA)
def prepare(cache):
    seg=np.load(D/'g31-light/evidence/parts-24hz.npz')
    label=seg['material'];views=seg['view_angle']
    under=np.load(D/'g33-parent/evidence/chassis.npz')['mask']
    impulse=np.load(D/'evidence/pulse.npz')['impulse']
    x=np.zeros((6,107,24,42),'f')
    for i in range(96):
        for k,mask in enumerate([label[i]==3,label[i]==2,np.isin(label[i],[1,4]),under[i]]):
            coverage=mask if k==3 else mask&~under[i]
            x[k,i]=down(coverage)
        x[4,i]=down((label[i]>0)*(1.-views[i].astype('f')/255.))
    for i,frame in enumerate(impulse):
        x[5,i]=cv.resize(frame.astype('f')/255.,(42,24),interpolation=cv.INTER_AREA)
    body=np.stack([pool(f)for f in x])
    contact=body[-1]
    # Hardware and shell at the same time cannot both own a token.
    hard=np.clip(body[3]*1.28,0,1)
    rubber=np.clip(body[0]*1.38,0,1)*(1.-hard)
    glass=np.clip(body[1]*1.55,0,1)*(1.-rubber)*(1.-hard)
    paint=np.clip(body[2],0,1)*(1.-rubber)*(1.-glass)*(1.-hard)
    data=np.stack([rubber,glass,paint,hard])
    data[data<.10]=0.
    data[:,contact>.015]=0
    # Reject blanket conditioning of future motion, vault and old damage.
    door=np.zeros_like(x[0])
    for t in range(96):
        tag,part,_,_=cv.split(cv.imread(str(cache/f'support-{t:03d}.png'),-1))
        door[t]=down((tag==1)&(part==64))
    old=pool(door)
    data[2][old>.01]=0
    data[:,:2]=0;data[:,29:]=0
    data[3,:8]=0;data[3,19:]=0
    print("coverage",np.count_nonzero(data,axis=(1,2,3)),np.max(body,axis=(1,2,3)))
    assert all(ch.any()for ch in data)
    np.savez_compressed(E/'surface.npz',parts=data,angle=body[4],contact=contact,old=old)
    print('surface coverage',np.count_nonzero(data,axis=(1,2,3)))
def detect(cache):
    masks={};rows=[]
    for i in range(6):
        src=D/'g33-parent/outputs'/f'parent-{i}.mp4'
        hot,car,p=observations(src,cache)
        # A contact-free emission may sit just above the silhouette.
        seed=(hot>=12).astype('u1')
        m=np.stack([cv.dilate(a,np.ones((5,5),'u1')) for a in seed])
        m[1:]=np.maximum(m[1:],np.roll(m,1,axis=0)[1:])
        m[:-1]=np.maximum(m[:-1],np.roll(m,-1,axis=0)[:-1])
        inflated=np.stack([cv.dilate(a,np.ones((3,3),'u1'))for a in car])
        m[(p>0)|(inflated<.02)]=0
        m[:13]=0
        masks[str(i)]=m.astype('f')
        rows.append(dict(index=i,source_cells=int(seed.sum()),volume=int(m.sum()),protected_overlap=int(((m>0)&(p>0)).sum())))
    np.savez_compressed(E/'sparks.npz',**masks)
    (E/'detector.json').write_text(json.dumps(rows,indent=1)+'\n')
if __name__=='__main__':
    if len(sys.argv)>1:detect(Path(sys.argv[1]))
    else:prepare(Path(".runtime/rebar/support"))
