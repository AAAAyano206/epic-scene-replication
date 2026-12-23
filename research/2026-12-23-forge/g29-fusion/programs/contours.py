"""Diagnostic only. Apply the Rebar contour test directly to RGB before lossy codecs."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json,re
cv.setNumThreads(1)
def reference(geo):
    d=Path(__file__).resolve().parents[2]
    v=cv.VideoCapture(str(d.parent/'2026-12-23-rebar/outputs/support.mp4'))
    slices={}
    for i in range(96):
        ok,x=v.read();assert ok
        tag=cv.imread(str(geo/f'support-{i:03d}.png'),-1)[:,:,0]
        edge=cv.Canny(cv.cvtColor(x,cv.COLOR_BGR2GRAY),34,95)>0
        car=cv.morphologyEx((tag==1).astype('u1'),cv.MORPH_GRADIENT,np.ones((7,7),'u1'))>0
        slices[str(i)]=np.stack(np.where(edge&car)).astype('uint16')
    np.savez_compressed(d/'g29-fusion/evidence/contours.npz',**slices)
def inspect(name,pixels):
    k=re.search('[a-f0-9-]{36}',Path('logs',name+'.receipt').read_text())[0]
    f=Path(Path('ramdir').read_text().strip())/(k+'.raw')
    series=[]
    with f.open('rb')as stream:
        for i,(y,x) in enumerate(pixels):
            rgb=np.frombuffer(stream.read(768*1344*3),'u1').reshape(768,1344,3)[72:-72]
            edge=cv.Canny(cv.cvtColor(rgb,cv.COLOR_RGB2GRAY),34,95)>0
            vals=cv.distanceTransform((~edge).astype('u1'),cv.DIST_L2,5)[y,x]
            assert len(vals)>=18
            series.append(round(float(np.percentile(vals,90)),3))
    scores=[round(float(np.median(series[a:b])),4) for a,b in [(31,39),(39,54),(54,96)]]
    return dict(name=name,scores=scores,frames=series)
if __name__=='__main__':
    if sys.argv[1]=='prepare':
        reference(Path(sys.argv[2]))
    else:
        with np.load('contours.npz') as file:pixels=[file[str(i)]for i in range(96)]
        print(json.dumps([inspect(f'{k}-{i}',pixels)for k in sys.argv[1:]for i in range(0 if k in ('anchor','guard') else 3,6)],indent=1))
