"""Hybrid final print. Never feed moving objects to the static radiance field."""
from pathlib import Path
from develop import Lab,cv,np,D,T,smooth,develop,json
from mist import Plume
import os,sys,hashlib
class Negative(Lab):
    def __init__(self,gs):
        super().__init__()
        self.cover=Path(gs) if gs else None
        self.mist=Plume(self.cam,D/'solve')
    def hybrid(self,i,im,z,dist,stat):
        stat['survey_pixels']=0;stat['survey_weight']=0.
        if self.cover:
            rgb=cv.imread(str(self.cover/f'{i}.png'),-1)
            depth=cv.imread(str(self.cover/f'{i}.depth.png'),-1)
            assert rgb is not None and depth is not None,i
            d=depth.astype('f')*(650./65535.)
            # Require agreement of the measured first surface, reject material and depth edges.
            span=np.maximum(.095,dist*.011)
            ok=smooth(1.-abs(d-dist)/span)
            edge=cv.dilate(dist,np.ones((5,5),np.uint8))-cv.erode(dist,np.ones((5,5),np.uint8))
            ok*=1.-smooth(edge/np.maximum(.14,dist*.028))
            ok*=smooth((dist-10.)/9.)*(rgb[...,3].astype('f')/255.)
            a=rgb[:,:,:3].astype('f');b=im.astype('f')
            # Floor reflections and moving contact shadows stay in the path-traced plate.
            contrast=np.abs(a-b).max(axis=2)
            ok*=1.-smooth((contrast-29)/47)
            ok*=.52
            stat['survey_pixels']=int((ok>.035).sum())
            stat['survey_weight']=round(float(ok.mean()),6)
            im=np.clip(b+(a-b)*ok[:,:,None],0,255).astype('uint8')
        return self.mist.apply(i,im,z)
def source(i):
    if i>=7069:return T/'stamped'
    if i>=6760:return T/'revised'
    if i>=6700:return T/'arrive'
    return T/'raw'
def frames():
    method=Negative(os.getenv('FILL'))
    dest=T/sys.argv[1];dest.mkdir(exist_ok=True)
    for k,i in enumerate(map(int,sys.argv[2:])):
        root=source(i)
        if (dest/f'{i}.json').exists() and (dest/f'{i}.jpg').exists():
            if json.loads((dest/f'{i}.json').read_text())['raw_hash']==hashlib.sha256((root/f'{i}.jpg').read_bytes()).hexdigest():continue
        img,stat=method.one(i,root)
        assert cv.imwrite(str(dest/f'{i}.jpg'),img,[cv.IMWRITE_JPEG_QUALITY,99])
        stat.update(raw_hash=hashlib.sha256((root/f'{i}.jpg').read_bytes()).hexdigest())
        (dest/f'{i}.json').write_text(json.dumps(stat)+'\n')
        if k%80==0:print(i,stat['nonzero'],stat['survey_pixels'],flush=True)
if __name__=='__main__':frames()
