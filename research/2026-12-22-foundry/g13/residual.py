"""Separate irreversible deflection and short load response in the G10 moving camera."""
from pathlib import Path
import sys,numpy as np,cv2 as cv
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'g12'))
from condition import build,xy,conf
h=np.load(D/'g13/programs/history.npz')
# Manual anchors at the visible lower window/roof junction in G10, not a hidden roof mesh.
support=np.asarray([[37,778,448],[38,798,454],[39,779,470],[40,770,487],
    [41,765,496],[42,746,509],[43,739,517],[44,725,516],[45,711,516],
    [47,693,516],[50,681,509],[53,680,506],[55,678,506],[60,675,508],[65,671,506],
    [70,666,508],[80,672,509],[95,687,516]],'f')
class History:
    def __init__(self,press=1.,memory=.58):
        self.press=press;self.memory=memory;self.bank=None
    def __call__(self,i,img,cur,w):
        # Preserve an early damage residual in the moving tangent frame of the visible panel.
        use=0
        pts=xy[i,3].copy();ok=conf[i,3]>.08
        if w is not None and ok.sum()>=3 and i<=42 and h['freeze'][i,3]>.99:
            a,b=pts[ok][[0,-1]]
            if np.linalg.norm(b-a)>22:
                u=b-a
                tri=np.float32([a,b,a+np.array([-u[1],u[0]])])
                gray=cv.cvtColor(img,cv.COLOR_BGR2GRAY).astype('f')
                band=gray-cv.GaussianBlur(gray,(0,0),4.)
                if self.bank is None and i>=30:
                    self.bank=(tri.copy(),band.copy(),w[3].copy(),float(np.linalg.norm(u)))
                if self.bank is not None:
                    base,signal,mask,span=self.bank
                    if .58<np.linalg.norm(u)/span<1.55:
                        mat=cv.getAffineTransform(base,tri)
                        old=cv.warpAffine(signal,mat,(1344,624))
                        visible=cv.warpAffine(mask,mat,(1344,624))*w[3]
                        # Never borrow detail if the observed surface disagrees in sign.
                        visible*=np.clip((band*old+3.)/14.,0.,1.)
                        d=np.clip(old-band,-24.,24.)*visible*self.memory*min(1.,(i-29)/3)
                        cur=cur+d[:,:,None];use=int(np.sum(abs(d)>.5))
        elastic=float(h['load'][i,4]);plastic=float(h['plastic'][i,4])
        mm=self.press*(16*plastic+3.5*elastic)
        if i>=38 and mm>0:
            x,y=[float(np.interp(i,support[:,0],v)) for v in support.T[1:]]
            # Plane pinned to road contact. Smooth compact support prevents moving road or roof into the ground.
            x0,y0=int(x)-200,int(y)-181
            dy,dx=np.mgrid[y0:y0+186,x0:x0+380].astype('f')
            height=np.clip((y-dy)/173.,0,1)
            weight=(np.sin(np.pi*height)**2)*np.maximum(0,1-((dx-x)/175.)**2)**2
            if w is not None:weight*=1.-.88*w[3,y0:y0+186,x0:x0+380]
            delta=mm*weight
            assert float(np.diff(dy-delta,axis=0).min())>.12
            patch=cv.remap(cur,dx,dy-delta,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
            cur[y0:y0+186,x0:x0+380]=patch
        return cur,dict(old_detail_pixels=use,plastic=plastic,pressure=elastic,requested_px=mm)
if __name__=='__main__':build('g13','yieldbody',History())
