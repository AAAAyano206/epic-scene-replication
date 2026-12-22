"""Track small *observed* post-impact creases in Light as generative conditions.
No substitute rendered material. No history sampled before the panel is visible.
"""
import numpy as np,cv2 as cv
cv.setNumThreads(1)
def unit_patch(center,sizes,shape):
    y,x=np.ogrid[:shape[0],:shape[1]]
    return (np.clip((1-((x-center[0])/sizes[0])**2-((y-center[1])/sizes[1])**2)*2,0,1)*255).astype('uint8')
def gray(im):
    return cv.cvtColor(im,cv.COLOR_BGR2GRAY)
class Patch:
    def __init__(self,im,center,sizes,name):
        self.name=name
        self.ref=gray(im)
        self.base=unit_patch(np.array(center)*3,np.array(sizes)*3,self.ref.shape)
        self.x=cv.goodFeaturesToTrack(self.ref,120,.012,5,mask=self.base,blockSize=7)
        assert self.x is not None
        self.prev=self.ref
        self.H=np.eye(2,3,dtype='f')
        self.conf=1.
        self.done=False
    def project(self,im):
        # Predict from last similarity, then verify each feature against the original reference.
        pred=cv.transform(self.x,self.H)
        term=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,22,.02)
        def lv(a,b,x,y):
            return cv.calcOpticalFlowPyrLK(a,b,x,y.copy(),winSize=(23,23),maxLevel=2,criteria=term,flags=cv.OPTFLOW_USE_INITIAL_FLOW)
        z,ok,e=lv(self.prev,im,pred,pred)
        dest,ok1,e1=lv(self.ref,im,self.x,z)
        back,ok2,_=lv(im,self.ref,dest,self.x)
        good=((ok1>0)&(ok2>0)&(e1<26)&(np.linalg.norm(back-self.x,axis=2)<1.8)&(np.linalg.norm(dest-pred,axis=2)<38)).ravel()
        H=None
        if good.sum()>=7:
            H,inlier=cv.estimateAffinePartial2D(self.x[good],dest[good],method=cv.RANSAC,ransacReprojThreshold=2.5)
        if H is None or inlier.sum()<6 or not .76<np.linalg.norm(H[0,:2])<1.32:
            self.conf=0.;self.done=True
            return 0
        self.H=H.astype('f');self.prev=im
        self.conf=float(min(1.,inlier.sum()/max(12,len(good)*.27)))
        return int(inlier.sum())
    def hold(self,frame,im,level):
        if self.done:return 0,0.
        n=self.project(im)
        if not n:return 0,0.
        # Transfer the crease (band-limited, luminance only), not a static reflection.
        h,w=im.shape
        band=cv.warpAffine(self.base,self.H,(w,h))
        x,y,a,b=cv.boundingRect(band)
        if a<10 or b<10:return 0,0.
        H=self.H.copy();H[:,2]-=[x,y]
        old=cv.warpAffine(self.ref,H,(a,b)).astype('f')
        roi=np.s_[y:y+b,x:x+a]
        now=im[roi].astype('f')
        def detail(v):return cv.GaussianBlur(v,(0,0),.82)-cv.GaussianBlur(v,(0,0),5.5)
        change=detail(old)-detail(now)
        weight=band[roi].astype('f')/255.*self.conf*level*np.clip((82-np.abs(old-now))/52,0,1)
        delta=cv.GaussianBlur(weight,(0,0),1.)*np.clip(change,-40,40)
        frame[roi]=np.clip(frame[roi].astype('f')+delta[:,:,None],0,255).astype('uint8')
        return n,round(float(np.mean(np.abs(delta))),4)
class Continuity:
    def __init__(self): self.zones=[]
    def update(self,frame,n,frozen):
        im=gray(frame);out=frame.copy()
        # Windows in 448-wide reference coordinates. Start only after verified visibility.
        if n==55:
            self.zones=[Patch(frame,(186,143),(27,17),'lamp'),Patch(frame,(132,123),(26,14),'plate'),Patch(frame,(263,123),(23,13),'flank')]
        stats=[]
        for p in self.zones:
            spots,delta=p.hold(out,im,.92*min(1.,(n-55)/3.)*frozen)
            stats.append((n,p.name,spots,round(p.conf,3),delta,*np.round(p.H.flatten(),5)))
        return out,stats
