"""Build camera-space part and contact controls from a single visibility pass."""
from props import D,a,p
import boom
boom.install()
import lens,numpy as np,cv2 as cv,sys
from pathlib import Path
cv.setNumThreads(1)
E=D/'evidence'
def generate(root, output, name='nested'):
    output.mkdir(parents=True,exist_ok=True)
    I,C,H=[np.zeros((107,256,448),'u1')for _ in range(3)]
    v=cv.VideoCapture(str(D/'outputs'/(name+'.mp4')))
    if not v.isOpened() or v.get(7)!=96 or v.get(5)!=24:
        raise ValueError('expected the 96-frame 24 Hz guide')
    for i in range(96):
        ok,f=v.read();assert ok
        if i in (0,95):cv.imwrite(str(output/('hero.png' if i==0 else 'end.png')),cv.copyMakeBorder(f,72,72,0,0,cv.BORDER_REPLICATE))
        b=cv.imread(str(root/(name+'-%03d.png'%i)),-1)
        id,part,z,vis=cv.split(b)
        edge=cv.morphologyEx(id,cv.MORPH_GRADIENT,np.ones((9,9),'u1'))
        damage=np.where((edge>0)|((id==1)&(part<100))|(cv.morphologyEx(z,cv.MORPH_GRADIENT,np.ones((5,5),'u1'))>5),255,0).astype('u1')
        touch=np.zeros_like(id)
        for k in range(max(0,5*i-2),min(480,5*i+3)):
            for q in p[k]:
                if q.force<=500:continue
                loc,depth=lens.project(np.array([[q.x,q.y,q.z]]),5*i)
                if depth[0]>0:cv.ellipse(touch,tuple(np.rint(loc[0]).astype(int)),(39,18),0,0,360,255,-1)
        if a.side[5*i]>500:touch[(id==1)&(part<100)]=255
        for m,f in [(I,vis),(H,damage),(C,touch)]:m[i,24:-24]=cv.resize(f,(448,208),interpolation=cv.INTER_AREA)
    for m in (I,H,C):m[96:]=m[95]
    assert all(m.any() for m in (I,H,C))
    np.savez_compressed(output/'control.npz',identity=I,contact=C,damage=H)
    print('nonzero',*[np.count_nonzero(m) for m in (I,C,H)])
if __name__=='__main__':generate(Path(sys.argv[1]),Path(sys.argv[2]))
