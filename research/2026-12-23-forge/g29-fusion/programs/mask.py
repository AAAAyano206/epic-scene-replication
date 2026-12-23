"""Reproject wheel material tags onto the native H3 token grid."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
D=Path(__file__).resolve().parents[2];e=D/'g29-fusion/evidence'
def run(root):
    v=np.zeros((107,24,42),'f')
    active=np.load(D/'evidence/pulse.npz')['impulse']
    for i in range(96):
        with np.load(root/f'{i*5:03d}.npz') as z:
            x,y=map(int,z['pos']);r=z['roi'][:,:,0]
            a=np.zeros((768,1344),'f')
            a[y+72:y+72+r.shape[0],x:x+r.shape[1]]=r==3
            v[i]=cv.resize(a,(42,24),interpolation=cv.INTER_AREA)
    # Protect a full latent-cell neighbourhood of an actual impact.
    keep=np.array([cv.dilate(cv.resize(x.astype('f'),(42,24),interpolation=cv.INTER_AREA),np.ones((3,3),'u1')) for x in active])
    def pool(z):return np.array([z[i*107//32:((i+1)*107+31)//32].max(0)for i in range(32)])
    car=pool(v);contact=pool(keep)
    mask=car.copy()
    mask[contact>0]=0
    mask[mask<.14]=0
    mask[:16]=0
    mask[28:]=0
    assert mask.any()
    np.savez_compressed(e/'tyres.npz',fraction=car,contact=contact,mask=mask)
    print('eligible cells',np.count_nonzero(mask),'by time',np.count_nonzero(mask,axis=(1,2)))
if __name__=='__main__':run(Path(sys.argv[1]))
