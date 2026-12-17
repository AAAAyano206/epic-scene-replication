"""Reconstruct static quayside facades from calibrated PandaSet road photographs."""
from pathlib import Path
import sys,numpy as np,cv2 as cv,json,hashlib,math
cv.setNumThreads(1)
root=Path(__file__).resolve().parent
size=(768,432)
def matrix(q):
    w,x,y,z=[q[k] for k in 'wxyz']
    return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def read(f):return json.loads(f.read_text())
def scan(base,scene,out,side=1):
    out.mkdir(parents=True,exist_ok=True);views=[];images=[];meta=[]
    ids=['right','front_right'] if side>0 else ['left','front_left']
    for ch,sensor in enumerate(ids):
        folder=base/scene/'camera'/(sensor+'_camera')
        poses=read(folder/'poses.json')
        t=read(folder/'intrinsics.json')
        K=np.array([[t['fx'],0,t['cx']],[0,t['fy'],t['cy']],[0,0,1.]])
        for i,item in enumerate(poses):
            img=folder/f'{i:02}.jpg';a=img.read_bytes()
            u=cv.imdecode(np.frombuffer(a,'u1'),1)
            h,w=u.shape[:2]
            if i==0 and ch==0:
                print(scene,w,h)
                tang=np.array(list(poses[-1]['position'].values()))-np.array(list(poses[0]['position'].values()))
                tang[2]=0;tang/=np.linalg.norm(tang)
                axes=np.stack([np.cross(tang,[0,0,1]),tang,[0.,0.,1.]])
                origin=np.array(list(poses[0]['position'].values()));origin[2]=0
            intr=np.diag([size[0]/w,size[1]/h,1.])@K
            p=axes @ (np.array(list(item["position"].values()))-origin)
            R=axes @ matrix(item['heading'])
            if i==40:print(sensor,p.round(2),R[:,2].round(2))
            view=np.eye(4);view[:3,:3]=R.T;view[:3,3]=-R.T@p
            views.append((intr,R,p,view));images.append(cv.resize(u,size,interpolation=cv.INTER_AREA))
            meta.append(dict(camera=sensor,frame=i,bytes=len(a),sha256=hashlib.sha256(a).hexdigest(),holdout=i%10==5))
    hold=np.array([r['holdout']for r in meta])
    chunks=[]
    for a in range(0,78,2):
        b=a+2
        K,R,p,V=views[a];L,S,q,W=views[b]
        A=S.T@R;t=S.T@(p-q)
        if abs(t[0])<.18:continue
        r0,r1,k0,k1,Q,_,_=cv.stereoRectify(K,None,L,None,size,A,t,flags=cv.CALIB_ZERO_DISPARITY,alpha=0)
        rectify=lambda k,r,f,im:cv.remap(im,*cv.initUndistortRectifyMap(k,None,r,f[:,:3],size,cv.CV_32FC1),cv.INTER_LINEAR)
        u,v=rectify(K,r0,k0,images[a]),rectify(L,r1,k1,images[b])
        # Forward camera translation points left in a side-facing view. Swap the sign when necessary.
        minimum=-128 if k1[0,3]>0 else 0
        disp=cv.StereoSGBM_create(minimum,128,5,P1=200,P2=800,uniquenessRatio=10,speckleWindowSize=90,speckleRange=2,disp12MaxDiff=1,mode=cv.STEREO_SGBM_MODE_SGBM_3WAY).compute(cv.cvtColor(u,cv.COLOR_BGR2GRAY),cv.cvtColor(v,cv.COLOR_BGR2GRAY))/16.
        pts=cv.reprojectImageTo3D(disp.astype('f'),Q)
        valid=(disp>minimum)&(pts[:,:,2]>6)&(pts[:,:,2]<66)
        P=pts[valid]@r0@R.T+p
        P[:,0]*=side
        ok=(P[:,2]>.08)&(P[:,2]<28)&(P[:,0]>5)
        chunks.append(np.column_stack((P[ok],u[valid][ok,::-1]/255.)).astype('f'))
    full=np.vstack(chunks);print('triangulated',full.shape)
    hist=np.histogram(full[full[:,2]>2.4,0],np.arange(0.,70.,.5))[0]
    print([(round(.5*i+.25,2),hist[i])for i in np.argsort(hist)[-10:]])
    with (root/f'{scene}-photos.json').open('w')as f:json.dump(meta,f,indent=1);f.write('\n')
    np.savez(out/'source.npz',samples=full,K=np.stack([v[0]for v in views]),views=np.stack([v[3]for v in views]),hold=hold,side=side)
    for i,img in enumerate(images):cv.imwrite(str(out/f'{i:03}.png'),img)
    top=np.zeros((360,800,3),'u1');a=full[full[:,2]>2.2];ii=np.clip(((a[:,1]+15)*4.8).astype(int),0,799);jj=np.clip(356-(a[:,0]*5.5).astype(int),0,359)
    top[jj,ii]=a[:,3:6][:,::-1]*255
    cv.imwrite(str(out/'plan.jpg'),top)
if __name__=='__main__':
    for s in sys.argv[2:]:scan(Path(sys.argv[1]),s,Path(sys.argv[1])/('survey'+s),-1 if s=='011' else 1)
