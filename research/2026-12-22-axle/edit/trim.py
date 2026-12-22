"""Recover the same projected registration plate and contact sparks at the matching instant."""
from measure import d,s
import numpy as np,cv2 as cv,subprocess as sp,csv
cv.setNumThreads(1)
def blur(v,r):return cv.GaussianBlur(v,(0,0),r)
def plate(src,mask):
    b,g,r=cv.split(src.astype('f'))
    key=(mask&(b-r>22)&(g-r>12)&(g>79)&(b-g>1)&(b-g<32)).astype('uint8')
    contours=cv.findContours(cv.morphologyEx(key,cv.MORPH_CLOSE,np.ones((5,5),'uint8')),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
    face=max(contours,key=cv.contourArea)
    rect=cv.minAreaRect(face)
    span=max(rect[1]);h=min(rect[1])
    assert 26<span<134 and 1.8<span/h<4.4,rect
    out=np.zeros_like(key)
    cv.fillConvexPoly(out,cv.convexHull(face),255)
    out=cv.dilate(out,np.ones((7,7),'uint8'))
    return blur(out.astype('f')/255.,1.3),[*rect[0],span,h]
def run():
    ids=np.load(s/'ids.npz')['ids']
    support=np.load(d/'inputs/support.npz')['projection']
    shot=cv.VideoCapture(str(d/'outputs/graded.mp4'))
    original=cv.VideoCapture(str(s/'base-120.mp4'))
    enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-an','-c:v','libx264','-threads','2','-crf','13','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(d/'outputs/trim.mp4')],stdin=sp.PIPE)
    data=[]
    for n in range(96):
        ok,f=shot.read();assert ok
        ok,ref=original.read();assert ok
        for _ in range(4):assert original.grab()
        m=ids[(n*5+2)//4];car=m==4
        a,box=plate(ref,car)
        out=f.astype('f')
        # Recover the original 3D surface only on the small identification patch.
        patch=ref.astype('f')*np.array([.878,.911,.946],dtype='f')+1
        out+=(patch-out)*a[:,:,None]
        count=0
        if n>=36:
            w=min(1.,(n-35)*.33)
            plane=cv.resize(support[n],(1344,624)).astype('f')/255.
            edge=blur((m==5).astype('f'),1.5)
            under=blur(car.astype('f'),7.)*edge*plane
            out*=(1-w*.92*under.clip(0,.52))[:,:,None]
            # Carry only warm discrete high-frequency sparks from this time, never another image.
            b,g,r=cv.split(ref.astype('f'))
            y,x=np.where(car)
            region=np.zeros_like(plane);region[max(0,y.max()-43):,max(0,x.min()-146):x.max()+36]=1
            flash=region*(m==5)*(r>147)*(g>76)*(r-b>60)*(r-blur(r,2)>34)
            hot=flash*np.clip((r-94)/150.,0.,1.)
            count=int(flash.sum())
            out+=(hot+.85*blur(hot,1.2)+.90*blur(hot,3.5))[:,:,None]*np.array([21,93,165],dtype='f')*w
        data.append([n,*np.round(box,3),int((a>.5).sum()),count])
        enc.stdin.write(np.clip(out+.5,0,255).astype('uint8').tobytes())
    enc.stdin.close();assert enc.wait()==0
    with (d/'evidence/trim.csv').open('w') as h:
        writer=csv.writer(h,lineterminator='\n');writer.writerow(['frame','plate_cx','plate_cy','long_px','short_px','patch_area_px','warm_pixels']);writer.writerows(data)
if __name__=='__main__':run()
