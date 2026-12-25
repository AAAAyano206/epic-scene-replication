"""Image-only depth proposals on car-aligned planes. The surface is never filled from the render."""
import sys,json,cv2,hashlib,numpy as np
from pathlib import Path
from scipy.spatial.transform import Rotation
D=Path(__file__).resolve().parents[1]
cv2.setNumThreads(2)
def cam(q):
    az,horiz,h,pitch,roll,pan,f=q
    a=np.deg2rad(az);c=np.array([np.cos(a)*horiz,np.sin(a)*horiz,h])
    a+=np.deg2rad(pan)
    v=np.array([-np.cos(a),-np.sin(a),-np.tan(np.deg2rad(pitch))]);v/=np.linalg.norm(v)
    u=np.cross(v,[0,0,1]);u/=np.linalg.norm(u)
    r=np.array([u,np.cross(u,v),-v]).T@Rotation.from_euler('z',roll,degrees=True).as_matrix()
    return c,r,f
def project(q,x):
    c,r,f=cam(q);v=(np.array(x)-c)@r
    return [240,160]+v[...,:2]*[-f,f]/v[...,2,None]
log=D/'log'
C=json.loads((log/'cameras.json').read_text());meta=json.loads((log/'gallery.json').read_text())
def image(i):
    f=Path(sys.argv[1])/f'bat-{i:02}.jpg'
    assert hashlib.sha256(f.read_bytes()).hexdigest()==meta[i]['sha256']
    return cv2.resize(cv2.imread(str(f),0),(1440,960),interpolation=cv2.INTER_AREA).astype('float32')
def avg(x):return cv2.blur(x,(7,7))
def ncc(a,b):
    va=np.maximum(0,avg(a*a)-avg(a)**2);vb=np.maximum(0,avg(b*b)-avg(b)**2)
    return np.where((va>16)&(vb>16),(avg(a*b)-avg(a)*avg(b))/np.sqrt(np.maximum(va*vb,1)),-1.)
def sweep(label,group,axis,sgn):
    # 10 mm transverse sampling in each profile; no assumed body surface or image patch warps at export.
    width=2.18 if axis else .945
    v,u=np.mgrid[1.12:.06:-.01,-width:width:.01]
    dep=np.arange(.64,1.061,.01) if axis else np.arange(1.56,2.311,.01)
    views=[image(i) for i in group];obs=[]
    for z in dep:
        r=np.ones_like(v)*sgn*z
        X=np.stack([u,r,v] if axis else [r,u,v],axis=-1)
        rays=[project(C[str(i)]['params'],X) for i in group]
        samples=[cv2.remap(im,(3*uv).astype('float32'),None,cv2.INTER_LINEAR) for uv,im in zip(rays,views)]
        obs.append([ncc(samples[0],b) for b in samples[1:]])
    volume=np.asarray(obs);quality=volume.max(0);k=volume.argmax(0)
    pair=(quality[:2].min(0)>.78)&(np.abs(k[0]-k[1])<=3)
    pair&=(k[0]>0)&(k[1]>0)&(k[0]<len(dep)-1)&(k[1]<len(dep)-1)
    ref=np.rint(.5*(k[0]+k[1])).astype(int)
    held=np.take_along_axis(volume[:,2],ref[None],axis=0)[0]
    # Fourth image did not vote on the hypothesis. Require a strong, non-repeating peak.
    def limit(j):
        alt=np.where(np.abs(np.arange(len(dep))[:,None,None]-k[j])>=6,volume[:,j],-1).max(0)
        return quality[j]-alt>.065
    kept=pair&limit(0)&limit(1)&(held>.7)
    X=np.stack([u,sgn*dep[ref],v] if axis else [sgn*dep[ref],u,v],axis=-1)
    pts=X[kept].round(3).tolist()
    count,_=cv2.connectedComponents(kept.astype('uint8'))
    result=dict(views=group,grid_cells=kept.size,concordant=int(pair.sum()),validated=len(pts),islands=count-1,xyz_m=pts)
    print(label,kept.size,int(pair.sum()),len(pts),count-1,flush=True)
    return result
data={k:sweep(k,g,a,s) for k,g,a,s in [('tail',[15,14,17,16],0,-1),('nose',[5,4,7,6],0,1),('right',[10,9,11,8],1,-1),('left',[19,20,18,17],1,1)]}
(log/'planes.json').write_text(json.dumps(data,indent=1)+'\n')
