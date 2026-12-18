"""Depth-test measured static splats before air and photographic response."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json,os
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];T=D.parents[1]/'.runtime/slipway'
sys.path.insert(0,str(D/'aerosol'))
from air import Air
Y,X=np.mgrid[-293.5:294,-671.5:672].astype(np.float32)
RR=X*X+Y*Y
VIGNETTE=(1-.115*(RR/(710*710))**1.54).astype('f')
def smooth(x):
    u=np.clip(x,0,1)
    return u*u*(3-2*u)
def develop(col,idx,seed=True):
    # Cool shadows, warm metallic highlights. Fixed exposure on the entire shot.
    y=cv.cvtColor(col,cv.COLOR_BGR2GRAY)
    mid=cv.medianBlur(col,3)
    x=cv.min(col,cv.add(mid,(42,42,42,0))).astype('f')
    L=cv.LUT(y,np.interp(np.arange(256),[0,12,25,49,80,125,173,206,231,255],
                       [3,7,15,43,79,138,197,224,241,252]).astype('f'))
    x=L[:,:,None]+(x-y[:,:,None])*np.float32(.91)
    x*=np.array([1.004,1.005,1.008],'f');x+=np.array([2.85,1.2,-.05],'f')
    glow=cv.resize(np.maximum(x-189.,0),(336,147),interpolation=cv.INTER_AREA)
    # Small veiling flare with horizontal anamorphic tails, limited to actual highlights.
    glow=cv.GaussianBlur(glow,(0,0),4.6,sigmaY=1.98)
    x+=cv.resize(glow,(1344,588))*np.array([.129,.135,.18],np.float32)
    x*=VIGNETTE[:,:,None]
    if seed:
        x+=np.random.default_rng(76199+idx).standard_normal(size=(588,1344,1),dtype='f')*.93
    return np.clip(x+.5,0,255).astype('uint8')
class Lab:
    def __init__(self,folder='final-b'):
        self.cam=np.load(D/'solve/camera.npz');self.lens=self.cam['lens'];self.world=self.cam['world']
        self.air=Air(D/'solve/camera.npz',D/'solve/physics');self.bank=T/'block'/folder
    def one(self,i,root,skip=False):
        im=cv.imread(str(root/f'{i}.jpg'))
        h=cv.imread(str(root/'depth'/f'z{i}.png'),-1)
        assert im is not None and h is not None and h.dtype==np.uint16,i
        z=h.astype('f')*(650./65535.)
        # This exported Z is axial. Only the two air passes use Euclidean range.
        dist=z
        z=z*np.sqrt(1+RR/np.float32((self.lens[i-6120]*1344/36)**2))
        stat={'frame':i}
        if not skip:
            data=cv.imread(str(self.bank/f'{i}.png'),-1)
            dep=cv.imread(str(self.bank/f'{i}.depth.png'),-1).astype('f')*(650./65535.)
            mask=data[...,3].astype('f')/255.
            # Staged streets retain their near walls and all moving objects.
            # Never let a splat leak through a foreground silhouette.
            hold=cv.erode(dist,np.ones((5,5),np.uint8))
            alpha=mask*smooth((hold-dep-.4)/2.4)*smooth((dep-34)/24.)
            alpha*=smooth((hold-41.)/24.)*.86
            # Reject buildings reconstructed across either street. Visibility is
            # decided in metres, independent of the camera or screen position.
            mat=self.world[i-6120].astype("f")
            f=np.float32(self.lens[i-6120]*1344/36.)
            def world(j):return mat[j,3]+dep*((mat[j,0]*X-mat[j,1]*Y)/f-mat[j,2])
            wx=world(0);wy=world(1)
            keep=smooth((np.abs(wx-340)-13.8)/3.4)*smooth((np.abs(wy-640)-13.8)/3.4)
            alpha*=keep*smooth((world(2)+.2)/1.55)
            alpha*=smooth((dep-47)/18)*.79
            stat['nonzero']=int((alpha>.015).sum());stat['visible_area']=round(float(alpha.mean()),6)
            stat['near_leaks']=int(((hold<41)&(alpha>.001)).sum())
            # Premultiplied aerial perspective, no temporal reprojection.
            haze=np.minimum(.905,.245+dep*.0028)[:,:,None]
            src=data[:,:,:3].astype('f')*(1-haze)+np.array([218,218,216],'f')*haze
            delta=(src-im)*alpha[:,:,None]
            im=np.clip(im+cv.GaussianBlur(delta,(5,5),.79),0,255).astype('uint8')
            if hasattr(self,"hybrid"):im=self.hybrid(i,im,z,dist,stat)
            im=self.air.apply(i,im,z)
            stat.update({k:int(v) for k,v in self.air.last_stats.items()})
        return develop(im,i),stat
if __name__=='__main__':
    lab=Lab(os.environ.get('BLOCK','final-b'))
    source=T/sys.argv[1];out=T/sys.argv[2];out.mkdir(exist_ok=True)
    frames=list(map(int,sys.argv[3:])) if sys.argv[3:] else sorted(int(x.stem)for x in source.glob('*.jpg'))
    for k,i in enumerate(frames):
        if (out/f'{i}.json').exists() and (out/f'{i}.jpg').exists():continue
        pic,stat=lab.one(i,source)
        assert cv.imwrite(str(out/f'{i}.jpg'),pic,[cv.IMWRITE_JPEG_QUALITY,99])
        (out/f'{i}.json').write_text(json.dumps(stat)+'\n')
        if k%60==0:print(i,stat,flush=True)
