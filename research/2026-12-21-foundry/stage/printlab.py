"""Range-checked measured street compositing on a native 120 Hz negative."""
from pathlib import Path
import json,sys,os,hashlib
D=Path(__file__).resolve().parents[1]
P=D.parent/'2026-12-18-grit';S=D.parent/'2026-12-18-slipway'
Q=D.parents[1]/'.runtime/foundry'
G=Q.parent/'grit';T=Q.parent/'slipway'
sys.path[:0]=[str(P/'stage'),str(S/'stage')]
from lab import Stock,cv,np,stock,develop
from develop import RR,X,Y,smooth
import conform as c
O=D/'outputs'
F=D.parent/'2026-12-18-forge'
sys.path.insert(0,str(D/'street'))
from grade import compose
class Proof(Stock):
    def __init__(self):
        from wetprint import Plume
        from develop import Air
        from wake import entrain
        self.cam=np.load(S/'solve/camera.npz')
        self.lens,self.world=self.cam['lens'],self.cam['world']
        class BoundedAir(Air):
            @staticmethod
            def _visible(pixels,distance,forward,depth,width,height):
                # Discard particles behind the lens before casting to integer pixels.
                safe=np.isfinite(pixels).all(axis=1)&(forward>.12)
                xy=np.clip(np.where(safe[:,None],pixels,-2.),-2.,max(width,height)+1.)
                return Air._visible(xy,distance,forward,depth,width,height)
        self.air=BoundedAir(S/'solve/camera.npz',Q/'solve/physics')
        self.mist=Plume(self.cam,Q/'solve')
        self.mist.a[:,10]*=np.where(self.mist.a[:,11]==0,3.45,1.7)
        entrain(self.mist,Q/'solve')
        from blowoff import blowoff
        self.road_mist=blowoff(self.mist,D/"solve")
        from wear import Underseal
        self.wear=Underseal(D/"solve")
        from fragments import Scatter
        self.scatter=Scatter(Q/'solve')
        self.bank=Q/'street/final'
        self.print=np.array(json.loads((P/'evidence/print.json').read_text())['lut'],np.uint8)[:,None,:]
    def composite(self,i,im,dist,show=True):
        f=np.float32(self.lens[i-6120]*1344/36)
        z=dist*np.sqrt(1+RR/(f*f))
        # Reconstructed street coordinates are a physical holdout, even in an aerial view.
        mat=self.world[i-6120].astype('f')
        data=cv.imread(str(self.bank/f'{i}.png'),-1)
        dep=cv.imread(str(self.bank/f'{i}.depth.png'),-1).astype('f')*(650./65535.)
        assert data.shape==(588,1344,4) and dist.shape==dep.shape
        corrected,stats=compose(i,im,dist,mat,f,data,dep)
        if show:im=corrected
        stats["underseal_pixels"]=self.wear.apply(i,im,dist,mat,f)
        im,stats['projected_fragments']=self.scatter.apply(i,im,dist,mat,f)
        im=self.mist.apply(i,im,z)
        im=self.air.apply(i,im,z)
        return cv.LUT(stock(develop(im,i)),self.print),stats
    def frame(self,i,folder):
        p=folder/f'{i}.jpg'
        raw=cv.imread(str(p));z=cv.imread(str(folder/f'depth/z{i}.png'),-1)
        assert raw is not None and z is not None and z.dtype==np.uint16,i
        im,stat=self.composite(i,raw,z.astype('f')*(650./65535.))
        stat.update(sha256=c.sha(p),plate=folder.name)
        return im,stat
def print_range(folder,dest,indices):
    lab=Proof();dest.mkdir(exist_ok=True)
    for k,i in enumerate(indices):
        p=folder/f'{i}.jpg';out=dest/f'{i}.jpg';record=dest/f'{i}.json'
        if not p.is_file() or not (folder/f'depth/z{i}.png').exists():continue
        if out.exists() and record.exists() and (i<6760 or 'underseal_pixels' in record.read_text()) and json.loads(record.read_text())['sha256']==c.sha(p):continue
        im,row=lab.frame(i,folder)
        assert cv.imwrite(str(out),im,[cv.IMWRITE_JPEG_QUALITY,99])
        record.write_text(json.dumps(row)+'\n')
        if k%100==0:print(i,row['fraction'],flush=True)
if __name__=='__main__':
    folder=Path(sys.argv[1])
    print_range(folder,Q/sys.argv[2],range(*map(int,sys.argv[3:])))
