"""Estimate bounded scene response curves. No H3 image or alpha enters the renderer."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json,hashlib
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
O=D/'outputs'
def main(source,output):
    names=['nested','loose','locked']
    files=[O/(n+'.mp4')for n in names]
    streams=[cv.VideoCapture(str(p))for p in files]
    assert all(v.get(7)==96 and v.get(5)==24 for v in streams)
    coeff=np.zeros((96,12,4),'f');coeff[:,:,:3]=1.
    used=np.zeros((96,12),'i')
    lut=(np.arange(256,dtype='f')/255.)**2.2
    for t in range(96):
        frames=[v.read()[1]for v in streams]
        tag,part,_,_=cv.split(cv.imread(str(source/f'nested-{t:03}.png'),-1))
        car=tag==1
        for p,index in [(0,8),(64,9),(191,10)]:
            tag[car&(part==p)]=index
        for k in [1,2,3,4,8,9,10]:
            mask=cv.erode((tag==k).astype('u1'),np.ones((7,7),'u1'))
            loc=np.flatnonzero(mask)[::3]
            if len(loc)<90:continue
            samples=[lut[f.reshape(-1,3)[loc,::-1]] for f in frames]
            # Drop tail lamps and emergency light sources. Never match single pixels.
            valid=np.ptp(samples[0],axis=-1)<.16
            if valid.sum()<75:continue
            used[t,k]=valid.sum()
            q=np.array([np.quantile(x[valid],[.22,.48,.76],axis=0)for x in samples])
            x=q[0];y=q[1:].mean(axis=0)
            gain=np.median((y+.018)/(x+.018),axis=0)
            gain=np.clip(gain,.63,1.46)
            gain=np.clip(gain,gain.mean()-.14,gain.mean()+.14)
            lift=np.clip(np.median(y-x*gain),-.008,.009)
            coeff[t,k]=[*gain,lift]
    for v in streams:v.release()
    result=np.zeros((480,12,4),'f')
    for k in range(12):
        ok=np.flatnonzero(used[:,k])
        arr=coeff[:,k].copy()
        for j in range(4):
            if len(ok)>0:
                arr[:,j]=np.interp(np.arange(96),ok,arr[ok,j])
            # Global material dominates, slow variations are allowed from nearby views.
            x=.63*np.median(arr[:,j])+.37*np.convolve(np.pad(arr[:,j],9,mode='edge'),np.hanning(19)/9,mode='valid')
            result[:,k,j]=np.interp(np.arange(480)/5.,np.arange(96),x)
    assert np.isfinite(result).all()
    np.save(output/'light.npy',result)
    log=dict(inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
             tags=['unused','shell','vault','tug1','tug2','curb','cable','unused','wheel','port paint','glass','unused'],
             samples=(used>0).sum(axis=0).tolist(),median=result.mean(axis=0).round(5).tolist(),
             max_step=float(np.max(np.abs(result[1:]-result[:-1]))))
    log['mean']=log.pop('median')
    (output/'radiance.json').write_text(json.dumps(log,indent=1)+'\n')
    print(log['samples'],result.mean(axis=0)[[1,2,8,9,10]],log['max_step'])
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
