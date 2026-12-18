"""Estimate a fixed print curve from aligned H3 regions. Do not import any generated edges."""
import numpy as np,cv2 as cv
from pathlib import Path
D=Path(__file__).resolve().parents[1]
def stack(a,b):
    x,y=(cv.VideoCapture(str(D/'takes'/s)) for s in (a,b))
    u=[];v=[]
    for i in range(120):
        ok,p=x.read();ret,q=y.read();assert ok and ret
        if i%3:continue
        def small(z):return cv.resize(z,(336,147),interpolation=cv.INTER_AREA).astype('f')
        p=small(p);q=small(q)
        delta=q-p
        keep=(abs(delta).max(2)<28)&(abs(cv.Laplacian(p,cv.CV_32F)).max(2)<19)
        u.append(p[keep]);v.append(q[keep])
    x.release();y.release()
    return np.concatenate(u),np.concatenate(v)
def fit(samples):
    p=np.vstack([a for a,b in samples]);q=np.vstack([b for a,b in samples])
    # Fit a smooth, monotone response. Sparse values shrink toward the identity.
    fixed=[]
    for j in range(3):
        a=p[:,j].astype(int);b=q[:,j]-a
        counts=np.bincount(a,minlength=256)
        sums=np.bincount(a,weights=np.clip(b,-15,15),minlength=256)
        def filt(z):return cv.GaussianBlur(z.astype('f')[:,None],(1,41),7.).ravel()
        y=filt(sums)/(filt(counts)+28.)
        y=np.clip(1.15*y,-7,7)
        fixed.append(y*np.clip(np.minimum(np.arange(256),np.arange(255,-1,-1))/19.,0,1))
    lut=(np.stack(fixed,1)+np.arange(256)[:,None]).clip(0,255)
    assert np.all(np.diff(lut,axis=0)>0)
    return np.rint(lut).astype('uint8')[:,None,:]
if __name__=='__main__':
    import sys,json
    cv.setNumThreads(1)
    samples=[stack('input-front.mp4','cobalt.mp4')]
    if (D/'takes/quay.mp4').exists():samples.append(stack('input-strike.mp4','quay.mp4'))
    lut=fit(samples)
    print([len(a) for a,b in samples],lut[::32,0].tolist())
    f=D/'evidence/print.json'
    f.write_text(json.dumps(dict(samples=[len(a)for a,b in samples],lut=lut[:,0,:].tolist()))+'\n')
    g=D.parents[1]/'.runtime/grit'
    rows=[]
    for i in (6120,6515,6785,7095):
        p=cv.imread(str(g/'finish'/f'{i}.jpg'))
        rows.append(cv.resize(np.hstack([p,cv.LUT(p,lut)]),(948,207),interpolation=cv.INTER_AREA))
    cv.imwrite(str(g/'testgrade.jpg'),np.vstack(rows))
