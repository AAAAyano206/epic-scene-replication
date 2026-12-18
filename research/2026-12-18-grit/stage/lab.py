"""Develop a complete original camera negative. Composite only depth-visible static fields."""
from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parents[1];S=D.parent/'2026-12-18-slipway'
G=D.parents[1]/'.runtime/grit';T=G.parent/'slipway'
sys.path.insert(0,str(S/'stage'))
from wetprint import Negative,Plume
from develop import Air,cv,np,develop
r=np.arange(256)
levels=np.stack([np.interp(r,[0,16,32,62,107,160,208,232,255],v) for v in
    [[8,19,33,62,102,153,201,225,244],[6,17,32,62,106,158,204,227,247],[5,15,29,59,105,159,207,232,250]]],1).round().astype('uint8').reshape(256,1,3)
def stock(im):
    # Desaturate lacquer more than neutral concrete. Preserve red stop lamps.
    b,g,r=cv.split(im)
    blue=cv.subtract(b,cv.max(g,r))
    yellow=cv.subtract(cv.min(r,g),b)
    b=cv.addWeighted(b,1,blue,-.20,0)
    b=cv.addWeighted(b,1,yellow,.14,0)
    g=cv.addWeighted(g,1,yellow,-.055,0)
    im=cv.LUT(cv.merge((b,g,r)),levels)
    # Fractions of a pixel of optical falloff, not temporal averaging.
    return cv.addWeighted(im,.71,cv.GaussianBlur(im,(5,5),.85),.29,0)
class Stock(Negative):
    def __init__(self):
        super().__init__(T/'block/complete/final')
        self.air=Air(S/'solve/camera.npz',D/'solve/physics')
        self.mist=Plume(self.cam,D/'solve')
        self.mist.a[:,10]*=np.where(self.mist.a[:,11]==0,3.45,1.7)
        from wake import entrain
        entrain(self.mist,D/"solve")
    def frame(self,i,folder):
        pic,stat=self.one(i,folder)
        return stock(pic),stat
if __name__=='__main__':
    lab=Stock()
    src=G/sys.argv[1];dest=G/sys.argv[2];dest.mkdir(exist_ok=True)
    a,b,step=map(int,sys.argv[3:6])
    missing=0;written=0
    for i in range(a,b,step):
        p=src/f'{i}.jpg';out=dest/f'{i}.jpg';record=dest/f'{i}.json'
        if not p.exists() or not (src/f'depth/z{i}.png').exists():
            missing+=1;continue
        h=hashlib.sha256(p.read_bytes()).hexdigest()
        if record.exists() and json.loads(record.read_text()).get('stock')==2 and out.exists() and json.loads(record.read_text())['raw_hash']==h:continue
        pic,stat=lab.frame(i,src)
        assert cv.imwrite(str(out),pic,[cv.IMWRITE_JPEG_QUALITY,99])
        stat.update(raw_hash=h,stock=2)
        record.write_text(json.dumps(stat)+'\n')
        written+=1
        if written%80==0:print(i,written,flush=True)
    print('finished',written,'missing',missing)
