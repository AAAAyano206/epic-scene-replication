"""Fit a low-band reflection field on five real views and predict the sixth.
Input photographs stay private. This writes aggregate angular data only.
"""
from pathlib import Path
import sys,json,math,hashlib
import numpy as np, OpenEXR,cv2
from scipy.ndimage import gaussian_filter
output=Path(__file__).resolve().parents[1];root=output.parent/"2026-12-25-parallax"
base=Path(sys.argv[1]);photos=Path(sys.argv[2])
cal=json.loads((root/'cameras.json').read_text())
def exr(p,names):
    with OpenEXR.File(str(p),separate_channels=True) as h:
        return np.stack([h.channels()[c].pixels.copy() for c in names],axis=-1)
def unit(a):return a/(np.linalg.norm(a,axis=-1,keepdims=True)+1e-8)
S=[]
for j,idx in enumerate([0,1,2,7,8,11],1):
    def layer(k,n='XYZ'):
        return exr(base/'out'/f'pxcal{j}'/f'{k}-{j:04d}.exr',n)
    view=cal['fit'][str(idx)]
    color=cv2.imread(str(photos/f'{idx:02}.jpg'))
    color=cv2.resize(color,(560,375),interpolation=cv2.INTER_AREA).astype(float)[:,:,::-1]/255
    pos=layer('Position');n=unit(layer('Normal'));m=layer('IndexMA','R')[:,:,0]==2
    cam=np.array(view['cam_to_world']);e=unit(cam[:,3]-pos)
    mu=(n*e).sum(-1)
    r=2*mu[...,None]*n-e
    # Exclude boundaries, saturation, colored lamps, floor, sky and photographer masthead.
    mask=(cv2.erode(m.astype('uint8'),np.ones((17,17),'uint8'))>0)&(mu>.18)&(np.max(color,-1)<.9)&(np.ptp(color,axis=-1)<.18)
    mask[:52]=False
    y=np.power(np.clip((color[mask]+.055)/1.055,0,1),2.4)
    S.append((r[mask],r[mask]@cam[:,:3],y,mu[mask],idx))
def coord(r):
    x=((np.arctan2(r[:,1],r[:,0])+np.pi)*64/(2*np.pi)).astype(int)%64
    y=np.clip(((np.arcsin(np.clip(r[:,2],-1,1))/np.pi+.5)*32).astype(int),0,31)
    return y*64+x
def kernel(z,s):
    return gaussian_filter(z.reshape(32,64),s,mode=('nearest','wrap')).ravel()
def trial(train,test,beta):
    # Solve the low frequency angular map in log space using four Huber reweightings.
    def unpack(ss):
        direction,_,rgb,mu,_=ss
        return coord(direction),np.log(.002+rgb@np.array([.213,.715,.072])),np.log1p(24*(1-mu)**5)
    x,y,c=[np.concatenate(t) for t in zip(*[unpack(S[k]) for k in train])]
    z=y-beta*c
    w=np.ones_like(y)
    for _ in range(5):
        smooth=lambda vals:kernel(np.bincount(x,weights=vals,minlength=2048),1.0)
        light=(smooth(w*z)+np.median(z)*.5)/(smooth(w)+.5)
        w=np.minimum(1,.42/np.maximum(np.abs(z-light[x]),1.e-6))
    u,v,f=unpack(S[test])
    return round(float(np.mean(np.abs(v-light[u]-beta*f))),5)
trials=[]
for beta in [-.25,0.,.125,.25,.5,.75,1.]:
    errs=[trial([k for k in range(5) if k!=j],j,beta) for j in range(5)]
    trials.append(dict(beta=beta,dev=errs,average=round(float(np.mean(errs)),6)))
best=min(trials,key=lambda t:t['average'])
report=dict(trials=trials,n=[len(i[0]) for i in S],chosen=best['beta'],
    sixth={str(b):trial(range(5),5,b) for b in sorted(set((0.,1.,best['beta'])))})
print(report)
(output/'log/reflect.json').write_text(json.dumps(report,indent=1)+'\n')
