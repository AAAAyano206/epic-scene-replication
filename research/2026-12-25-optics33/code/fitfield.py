"""Recover a low-band reflected light field and relative paint response. No absolute radiometry."""
import cv2,numpy as np,json,OpenEXR,sys,time
from pathlib import Path
from inversecoat import fit,_best,_view_weights
tic=time.time()
reg,photos,buffers,out=map(Path,sys.argv[1:5])
cal=json.loads(reg.read_text())
def read(f,channels):
 with OpenEXR.File(str(f),separate_channels=True) as h:
  return np.stack([h.channels()[c].pixels.copy() for c in channels],-1)
def unit(a):return a/(np.linalg.norm(a,axis=-1,keepdims=True)+1e-8)
data=[];rng=np.random.default_rng(3301)
for j,n in enumerate([0,1,2,7,8,11],1):
 def layer(tag,ch='XYZ'):return read(buffers/f'pxcal{j}'/f'{tag}-{j:04}.exr',ch)
 cam=np.array(cal['fit'][str(n)]['cam_to_world'])
 img=cv2.resize(cv2.imread(str(photos/f'{n:02}.jpg')),(560,375),interpolation=cv2.INTER_AREA)[:,:,::-1].astype(float)/255
 v=unit(cam[:,3]-layer('Position'));normal=unit(layer('Normal'));mu=(normal*v).sum(2)
 mask=cv2.erode((layer('IndexMA','R')[:,:,0]==2).astype('uint8'),np.ones((15,15),'uint8'))>0
 mask&=(mu>.225)&(img.max(2)<.90)&(np.ptp(img,axis=2)<.14);mask[:54]=False
 r=2*mu[:,:,None]*normal-v
 if "turntable" in sys.argv:r=r@cam[:,:3]
 sel=rng.choice(mask.sum(),size=min(1350,mask.sum()),replace=False)
 data.append((r[mask][sel],((img[mask][sel]+.055)/1.055)**2.4,mu[mask][sel],np.full(len(sel),j)))
r,y,mu,ids=[np.concatenate(a) for a in zip(*data)]
# Approximate capture lighting with a normalized, nonnegative angular basis. The shell is stationary.
def kernel(train):
 # Fit 128-lobe environment using training cameras only. Illumination scale is ambiguous.
 a=np.arange(128);z=(a+.5)/64-1;p=a*2.39996322973
 L=np.stack([np.sqrt(1-z*z)*np.cos(p),np.sqrt(1-z*z)*np.sin(p),z],1)
 dist=np.maximum(1-r@L.T,0)
 F=.048+.952*(1-mu)**5
 ndf=np.exp(-dist/.025);ndf/=ndf.sum(1,keepdims=True)
 light=(ndf[train].T@(np.maximum(y[train]-.005,0)/F[train,None]))/(ndf[train].sum(0)[:,None]+1.25)
 bank=[]
 for rough in roughness:
  w=np.exp(-dist/(.009+rough**2*.63))
  bank.append((w@light)/(w.sum(1,keepdims=True)+1e-8)*F[:,None])
 return np.stack(bank),light
roughness=[.06,.105,.16,.225,.32]
results=[]
for j in range(1,7):
 a=ids!=j;spec,_=kernel(a)
 k,b,g=_best(y[a],spec[:,a],_view_weights(ids[a]))
 pred=np.clip(b+g*spec[k,~a,:],0,1)
 results.append(dict(held=j,n=int((~a).sum()),roughness=roughness[k],mae=float(abs(y[~a]-pred).mean()),flat_mae=float(abs(y[~a]-np.median(y[a],axis=0)).mean())))
spec,light=kernel(ids>0)
globalfit=fit(y,np.zeros_like(y),spec,roughness,ids)
globalfit['shared_field_internal_mae']=globalfit.pop('holdout_mae')
globalfit.update(camera_frame='turntable' in sys.argv,views=results,n=len(ids),field128=light.round(6).tolist(),seconds=time.time()-tic)
out.write_text(json.dumps(globalfit,indent=1))
print({k:v for k,v in globalfit.items() if k not in ['field128','views']})
print(np.mean([[x['mae'],x['flat_mae']]for x in results],0))
