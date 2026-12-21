"""Range-checked measured street compositing on a native 120 Hz negative."""
from pathlib import Path
import json,sys,os,hashlib
D=Path(__file__).resolve().parents[1]
P=D.parent/'2026-12-18-grit';S=D.parent/'2026-12-18-slipway'
Q=D.parents[1]/'.runtime/forge'
G=Q.parent/'grit';T=Q.parent/'slipway'
sys.path[:0]=[str(P/'stage'),str(S/'stage')]
from lab import Stock,cv,np,stock,develop
from develop import RR,X,Y,smooth
import conform as c
O=D/'outputs'
class Proof(Stock):
    def __init__(self):
        super().__init__()
        from fragments import Scatter
        self.scatter=Scatter(P/'solve')
        self.bank=Q/'survey/final'
        self.print=np.array(json.loads((P/'evidence/print.json').read_text())['lut'],np.uint8)[:,None,:]
    def composite(self,i,im,dist,show=True):
        f=np.float32(self.lens[i-6120]*1344/36)
        z=dist*np.sqrt(1+RR/(f*f))
        # Reconstructed street coordinates are a physical holdout, even in an aerial view.
        mat=self.world[i-6120].astype('f')
        data=cv.imread(str(self.bank/f'{i}.png'),-1)
        dep=cv.imread(str(self.bank/f'{i}.depth.png'),-1).astype('f')*(650./65535.)
        assert data.shape==(588,1344,4) and dist.shape==dep.shape
        mask=data[...,3].astype('f')/255.
        def world(j):return mat[j,3]+dep*((mat[j,0]*X-mat[j,1]*Y)/f-mat[j,2])
        wx=world(0);wy=world(1);wz=world(2)
        keep=smooth((abs(wx-340.)-13.95)/2.5)*smooth((abs(wy-640.)-13.95)/2.5)
        keep*=smooth((wz-.48)/2.1)
        hold=cv.erode(dist,np.ones((5,5),'uint8'))
        ok=smooth((hold-dep-.14)/1.55)*smooth((hold-16.)/10.)*smooth((dep-10.)/7.)
        high=cv.erode(mask,np.ones((7,7),'uint8'))
        density=cv.GaussianBlur(mask,(19,19),4.3)
        a=mask*keep*ok*smooth((density-.2)/.62)*(.42+.58*high)
        # Use measured radiance only in a dense projected neighbourhood.
        fog=np.minimum(.84,.198+dep*.00275)[:,:,None]
        src=data[:,:,:3].astype('f')*(1-fog)+np.array([217,216,214],'f')*fog
        diff=src-im
        divergence=np.mean(np.abs(diff),2)
        a*=.56*(1.-.8*smooth((divergence-28)/72))
        a*=smooth((dist-17.)/10.)
        a*=smooth((cv.GaussianBlur(a,(9,9),2.)-.012)/.068)
        stats=dict(frame=i,raw=int(np.count_nonzero(mask>.015)),visible=int(np.count_nonzero(a>.015)),
                   fraction=round(float(np.mean(a>.015)),6),weight=round(float(a.mean()),6),
                   near_leaks=int(np.count_nonzero((hold<16)&(a>.001))),maximum=round(float(a.max()),6))
        if show:
            # Blend before atmospheric and optical response, never across time.
            im=np.clip(im+a[:,:,None]*diff+.5,0,255).astype('uint8')
        # The old synthetic reconstruction is excluded from this pass.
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
        if out.exists() and record.exists() and 'projected_fragments' in record.read_text() and json.loads(record.read_text())['sha256']==c.sha(p):continue
        im,row=lab.frame(i,folder)
        assert cv.imwrite(str(out),im,[cv.IMWRITE_JPEG_QUALITY,99])
        record.write_text(json.dumps(row)+'\n')
        if k%100==0:print(i,row['fraction'],flush=True)
if __name__=='__main__':
    folder=Path(sys.argv[1])
    print_range(folder,Q/sys.argv[2],range(*map(int,sys.argv[3:])))
