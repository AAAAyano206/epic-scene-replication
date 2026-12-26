"""Six views, measured road orientations, Gaussian splats and a ground receiver."""
import numpy as np, cv2 as cv, time,sys,json,os
from pathlib import Path
from train import t,gpu,camera,raster
from occlusion import ground_visibility
ANGLES=[0,45,90,135,180,-90]
STATIONS=[2,8,14,20,26,32]
def road(g,i):
    j=np.argsort(abs(g['ground_frame']-i))[:4]
    n=np.median(g['ground_normal'][j],0);n=n/np.linalg.norm(n)
    return n,float(np.median(g['ground_height'][j]))
def view(angle,dist,n,h):
    a=camera(angle,dist,np.arcsin(n[2]),h).cpu().numpy()
    u,v=n[:2]/np.linalg.norm(n[:2])
    a[:2]=np.array([[v,u],[-u,v]])@a[:2]
    return a
def savepng(f,v):
    assert np.isfinite(v).all()
    assert cv.imwrite(str(f),np.round(255*np.clip(v[...,::-1],0,1)).astype('uint8'))
def shade(q,c,V,K):
    x,r,rot,op,dc,sh=c
    return t.sigmoid(dc+(sh*(-V[2,:3])[:,None,None]).sum(0))
def draw(c,V,K,col):
    rgb,m=raster(*c[:4],col,V,K,800,600,mode='RGB+ED')
    return rgb[...,:3].cpu().numpy(),m.cpu().numpy(),rgb[...,3].cpu().numpy()
def blend(bg,im,m,shad):
    return im+bg*np.power(shad[...,None],1/2.2)*(1-m)
def frame(i,a,g,street,xyz,op):
    q=dict(np.load(street/f'{i:02}.npz'));n,h=road(g,i)
    dist=6.95 if abs(a)==90 else 8.38
    V=view(a,dist,n,h);K=q['K']
    assert np.max(np.abs(-V[:3,1]-n))<1.e-5
    vis=ground_visibility(xyz,op,V,K,600,800)
    return q,gpu(V),gpu(K),vis
def stat(i,a,m,d,vis,q):
    y,x=np.where(m[:,:,0]>.5);b=[int(v)for v in [x.min(),y.min(),x.max(),y.max()]]
    assert min(b[0],b[1],799-b[2],599-b[3])>0
    return dict(station=i,angle=a,box=b,alpha_area=len(x),occlusion=float(vis.min()),
        nearer_street_fraction=float((q['depth'][y,x]+.35<d[y,x]).mean()))
def scene(car,street):
    m=np.load(car/'model.npz');xyz=m['x'];op=m['opacity']
    g=np.load(street/'ground.npz')
    c=[gpu(m[k])for k in ('x','r','quat','opacity','dc','sh')]
    return xyz,op,g,c
@t.no_grad()
def batch(car,street,dest):
    start=time.time();dest.mkdir(parents=True,exist_ok=True)
    xyz,op,g,c=scene(car,street);res=[]
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,street,xyz,op)
        im,m,d=draw(c,V,K,shade(q,c,V,K))
        out=blend(q['rgb'],im,m,vis)
        res.append(stat(i,a,m,d,vis,q));print(res[-1]['box'],flush=True)
        savepng(dest/f'{j:02}.png',out)
    (dest/'report.json').write_text(json.dumps(dict(frames=res,elapsed=time.time()-start),indent=1)+'\n')
if __name__=='__main__':batch(*map(Path,sys.argv[1:]))
