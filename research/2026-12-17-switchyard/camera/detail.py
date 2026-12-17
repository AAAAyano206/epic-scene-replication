"""One-to-one pixel window on the slow-motion master, no second simulation."""
from pathlib import Path
import cv2 as cv
import numpy as np
import json,sys
from path import camera
ROOT=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
START,END=6220,6580
def project(eye,aim,mm,roll,point):
    f=aim-eye;f/=np.linalg.norm(f);r=np.cross(f,[0.,0.,1.]);r/=np.linalg.norm(r)
    u=np.cross(r,f);v=point-eye
    ang=-np.radians(roll)
    mat=np.array([[np.cos(ang),-np.sin(ang)],[np.sin(ang),np.cos(ang)]])
    xy=mat @ np.array([v@r,v@u]) * (mm*1920/(36.*(v@f)))
    return xy*[1,-1]+[960,420]
def arc():
    s=np.load(ROOT/'physics/state.npz')['state'];ev=json.loads((ROOT/'physics/events.json').read_text())
    path=[]
    for i in range(START,END):
        cam=camera(s,i/120,ev,'impact')
        vault,first,second=[project(*cam,s[i,j,:3]+[0,0,1.22 if j==2 else .74*np.cos(s[i,j,5])]) for j in [2,11,12]]
        blend=np.clip((i-6304)/61.,0,1);blend=blend**2*(3.-2.*blend)
        swing=(1.-blend)*first+blend*second
        lead=.31*(1.-np.clip((i-6380)/52.,0.,1.))
        path.append(swing*(1.-lead)+vault*lead)
    # Smooth the two-axis crop centre only. Pixel samples never mix times.
    ker=np.exp(-.5*(np.arange(-21,22)/9.)**2);ker/=ker.sum()
    center=np.stack([np.convolve(np.pad(a,(21,21),mode='edge'),ker,'valid') for a in np.array(path).T],1)
    size=np.array([1024,448]);return np.rint(np.clip(center-.5*size,0,[1920,840]-size)).astype(int)
if __name__=='__main__':
    root=Path(sys.argv[1]);out=root/'details';out.mkdir(exist_ok=True)
    timeline=arc()
    for i,(x,y) in enumerate(timeline,START):
        src=root/'slowgrade'/f'{i:04d}.jpg'
        if not src.is_file() and '--partial' in sys.argv:break
        img=cv.imread(str(src));assert img.shape==(840,1920,3)
        assert cv.imwrite(str(out/src.name),img[y:y+448,x:x+1024],[cv.IMWRITE_JPEG_QUALITY,99])
    np.savetxt(ROOT/'evidence/detail-crop.csv',np.c_[np.arange(START,END),timeline],delimiter=',',fmt='%d',header='source_120fps,x,y',comments='')
