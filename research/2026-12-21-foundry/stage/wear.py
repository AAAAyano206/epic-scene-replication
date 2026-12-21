"""Texture real visible surfaces in the body frame, using metric camera depth."""
import cv2 as cv
import numpy as np
from fragments import basis

def clamp(v):
    return np.clip(v,0.,1.)

class Underseal:
    def __init__(self,source):
        rng=np.random.default_rng(51418)
        self.state=np.load(source/'state.npz')['state']
        self.mud=np.zeros((1024,2048),np.float32)
        for h,w,weight in [(12,32,.29),(43,92,.21),(210,390,.21),(512,1024,.18),(1024,2048,.11)]:
            self.mud+=weight*cv.resize(rng.standard_normal((h,w)).astype('f'),(2048,1024),interpolation=cv.INTER_CUBIC)
        # The two masks use the same metric scale. Marks run along the chassis.
        self.streaks=np.zeros_like(self.mud)
        for j in range(1890):
            x,y=rng.integers([200,200],[1860,820])
            cv.line(self.streaks,(int(x),int(y)),(int(x+rng.integers(8,113)),int(y+rng.integers(-7,6))),float(rng.uniform(.04,1)),int(rng.integers(1,4)))
        self.streaks=cv.GaussianBlur(self.streaks,(5,5),.92)
    def apply(self,i,img,z,mat,f):
        affected=0
        for j in [11,12]:
            a=self.state[i,j]
            # There is no visible undertray until the respective roll starts.
            if abs(a[5])<.26:continue
            R=basis(a).astype('f')
            center=(a[:3]-mat[:3,3]) @ mat[:3,:3]
            if center[2]>3:continue
            dz=-center[2]
            r=3.15
            if dz>r and (abs(center[0])*f>672*(dz+r)+r*f or abs(center[1])*f>294*(dz+r)+r*f):continue
            yy,xx=np.nonzero((z>dz-r)&(z<dz+r))
            if not len(xx):continue
            v=z[yy,xx]
            xyz=np.column_stack(((xx-671.5)*v/f,(293.5-yy)*v/f,-v)).astype('f')
            w=xyz @ mat[:3,:3].T
            height=w[:,2]+mat[2,3]
            x,y,h=((w+(mat[:3,3]-a[:3])) @ R).T
            select=(height>.045)&(np.abs(x)<.87)&(np.abs(y)<2.48)&(h<.32)&(h>-.16)
            if not select.any():continue
            xx,yy,x,y,h=map(lambda k:k[select],(xx,yy,x,y,h))
            # Guard the tread, road, and silhouettes. Blend the coarser mip at distance.
            alpha=clamp((.32-h)*6)*clamp((.87-np.abs(x))*8)*clamp((2.48-np.abs(y))*5)
            alpha*=clamp((height[select]-.045)*10)*clamp((.17-h)*6+.43)
            alpha*=clamp((abs(a[5])-.26)*3.)
            alpha*=clamp((58.-v[select])/36.)
            u=(1024+y*342+h*70).astype('f')[:,None]
            t=(512+x*342-h*63).astype('f')[:,None]
            def sample(a):
                return np.concatenate([cv.remap(a,u[n:n+30000],t[n:n+30000],cv.INTER_LINEAR)[:,0]for n in range(0,len(u),30000)])
            mud=sample(self.mud)
            lines=sample(self.streaks)
            old=img[yy,xx].astype('f')
            dust=clamp(.58+mud*.76)
            tint=np.array([49,59,66],np.float32)
            dirty=old*(.64+.21*mud[:,None])+dust[:,None]*tint*.42
            dirty+=lines[:,None]*np.array([51,52,53],np.float32)
            # Filter the shading residual only. Preserve the occlusion boundary.
            shade=np.zeros_like(img,dtype=np.float32)
            shade[yy,xx]=(dirty-old)*alpha[:,None]
            shade=cv.GaussianBlur(shade,(9,9),1.94)
            out=old+shade[yy,xx]*(.72*clamp(alpha*3))[:,None]
            img[yy,xx]=np.clip(out+.5,0,255).astype('uint8')
            affected+=int((alpha>.08).sum())
        return affected
