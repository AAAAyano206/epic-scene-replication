"""Fit a low-band reflection field on five real views and predict the sixth.
Input photographs stay private. This writes aggregate angular data only.
"""
from pathlib import Path
import sys,json,math,hashlib
import numpy as np, OpenEXR,cv2
from scipy.ndimage import gaussian_filter
root=Path(__file__).resolve().parents[1]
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
def fit(train,axis,s):
    X=np.concatenate([coord(S[k][axis]) for k in train])
    V=np.concatenate([S[k][2] for k in train])
    den=kernel(np.bincount(X,minlength=2048),s)
    fields=np.stack([(kernel(np.bincount(X,weights=v,minlength=2048),s)+3*np.mean(v))/(den+3) for v in V.T],-1)
    return fields,V.mean(0)
def score(axis,s):
    errors=[]
    for k,(a,b,Y,mu,idx) in enumerate(S):
        f,mean=fit([l for l in range(6) if l!=k],axis,s)
        pred=f[coord(S[k][axis])]
        errors.append([round(float(np.mean(abs(pred-Y))),6),round(float(np.mean(abs(mean-Y))),6)])
    return errors
fits=[]
for axis in range(2):
    for scale in [1.,2.,4.]:
        errs=score(axis,scale)
        fits.append(dict(axis=['body','camera'][axis],blur=scale,holdout=errs,average=np.mean(errs,axis=0).round(6).tolist()))
best=min(fits,key=lambda v:v['average'][0])
C=[fit(range(6),i,best['blur'])[0] for i in range(2)]
# Half-height width in the measured material distribution. No sample color or texture is reused.
src=base/'assets/probe.bsdf'
assert hashlib.sha256(src.read_bytes()).hexdigest()==json.loads((root/'assets.json').read_text())['probe.bsdf']['sha256']
curve=np.fromfile(src,dtype='<f4',count=128,offset=1584)
half=float(np.interp(.5,(curve/curve[0])[:24][::-1],np.arange(24)[::-1]))
theta=(half/127)**2*np.pi/2
# GGX relative peak 1/2 at theta. Cycles uses alpha = roughness squared.
alpha=np.sqrt(np.sin(theta)**2/(np.sqrt(2)-np.cos(theta)**2))
rough=float(np.sqrt(alpha))
# A bounded appearance transfer; no absolute irradiance, white balance or exposure calibration.
light=C[['body','camera'].index(best['axis'])]
p10,p50,p90=np.percentile(light.mean(1),[10,50,90])
F=dict(counts=[len(t[2]) for t in S],trial=fits,best=best,half_width_degrees=round(float(np.rad2deg(theta)),5),coat_roughness=round(rough,6),
    luminance_p10_p50_p90=[float(x) for x in [p10,p50,p90]],
    gain=float(np.clip((p90/p50)**.2,.95,1.24)),
    comment='Output-referred reflection only. Preserve the production HDR for actual radiance.')
(root/'inverse.json').write_text(json.dumps(F,indent=1)+'\n')
np.savez_compressed(root/'directions.npz',body=C[0].reshape(32,64,3),camera=C[1].reshape(32,64,3))
print(F['counts'],best,F['coat_roughness'],F['gain'])
