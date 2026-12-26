"""Read reconstructed street depth and multi-camera probes, never the test photos.
Build Blender coordinates using the same ground alignment as R49."""
import sys,numpy as np,cv2 as cv,json
from pathlib import Path
def pose(a,dist,n,h):
    s,c=np.sin(np.deg2rad(a)),np.cos(np.deg2rad(a));p=n[2];q=np.sqrt(1-p*p)
    V=np.eye(4);V[:3,:3]=[[c,0,-s],[p*s,-q,p*c],[-q*s,-p,-q*c]]
    V[:3,3]=[0,q*h-p*dist,q*dist+p*h]
    u,v=n[:2]/np.linalg.norm(n[:2]);V[:2]=np.array([[v,u],[-u,v]])@V[:2]
    V[:3,:3]=V[:3,:3][:,[2,0,1]]
    assert np.linalg.norm(-V[:3,2]-n)<1e-5
    return V
def build(name):
    src=Path('../unify43/out')/name;root=Path('plates')/name;root.mkdir(parents=True,exist_ok=True)
    g=np.load(src/'ground.npz')
    H,W=512,1024;yy,xx=np.mgrid[:H,:W];a=(.5-(xx+.5)/W)*np.pi*2;b=(.5-(yy+.5)/H)*np.pi
    world=np.stack([np.cos(a)*np.cos(b),np.sin(a)*np.cos(b),np.sin(b)],-1)
    rows=[]
    for k,(ang,i) in enumerate(zip([0,45,90,135,180,-90],[2,8,14,20,26,32]),1):
        q=np.load(src/f'{i:02}.npz');K=q['K'];plate=q['rgb'].clip(0,1)
        order=np.argsort(abs(g['ground_frame']-i))[:4]
        n=np.median(g['ground_normal'][order],axis=0);n/=np.linalg.norm(n)
        h=float(np.median(g['ground_height'][order]));dist=6.95 if abs(ang)==90 else 8.38
        V=pose(ang,dist,n,h);camera=np.linalg.inv(V)@np.diag([1,-1,-1,1])
        probe=np.load(src/'multi'/f'{i:02}.npz')
        env=probe['env']**2.2;seen=probe['observed']
        pc=world@V[:3,:3].T
        coord=np.stack([np.arctan2(pc[...,0],pc[...,2])/(2*np.pi)+.5,np.arcsin(pc[...,1].clip(-1,1))/np.pi+.5],-1)
        xy=(coord*np.array([128,64])-.5).astype('f');rgb=cv.remap(env,xy,None,cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)
        strength=cv.remap(seen.astype('f'),xy,None,cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)[...,None]
        # Unseen hemisphere: sky and asphalt estimated from this GS image.
        sky=np.percentile(plate[:175].reshape(-1,3),96,axis=0)**2.2
        asphalt=np.median(plate[-52:,180:620].reshape(-1,3),axis=0)**2.2
        z=world[...,2:]
        atlas=rgb.copy()
        # Actual camera projection of the measured forward view.
        rayf=pc@K.T;uv=(rayf[:,:,:2]/np.maximum(.01,rayf[:,:,2:])).astype('f')
        inside=(rayf[...,2]>.01)&(uv[...,0]>0)&(uv[...,0]<799)&(uv[...,1]>0)&(uv[...,1]<599)
        target=cv.remap(plate,uv,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)**2.2
        up=np.clip((z-.10)*3.2,0,1);low=np.clip(-z*3.5,0,1)
        # Retain known bins. Smooth unobserved directions toward the fitted dome.
        alt=rgb*(1-up)*(1-low)+sky*up*1.5+asphalt*low
        atlas=rgb*strength+alt*(1-strength)
        atlas[inside]=.30*atlas[inside]+.70*target[inside]
        hard=np.array([.15,.12,.98]);hard/=np.linalg.norm(hard)
        dome=sky*(.8+1.4*np.maximum(z,0))*(1-low)+asphalt*low
        sun=np.exp(((world@hard)-1)*65.)[...,None]*sky*3.0
        image=cv.resize(plate[195:600,40:760],(1440,810),interpolation=cv.INTER_CUBIC)
        assert cv.imwrite(str(root/f'{k}-street.png'),np.uint8((image[...,::-1].clip(0,1)*255).round()))
        for label,buf in [('full',atlas),('plain',dome)]:
            assert cv.imwrite(str(root/f'{k}-{label}.hdr'),np.ascontiguousarray(buf[...,::-1],'f'))
        rows.append(dict(station=i,angle=ang,mat=camera.tolist(),focal=float(K[0,0]*36/720),
           shiftx=float((400-K[0,2])/720),shifty=float((K[1,2]-397.5)/720),
           coverage=float(seen.mean()),sky=sky.tolist(),road=asphalt.tolist()))
    (root/'cams.json').write_text(json.dumps(rows,indent=1)+'\n')
if __name__=='__main__':build(sys.argv[1])
