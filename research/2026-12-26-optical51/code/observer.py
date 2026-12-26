"""Novel pinhole views from the fitted Málaga gaussians, no source photographs."""
import numpy as np,json,time,sys
from pathlib import Path
import torch,gsplat
from PIL import Image
CLOSE=[
 ((3.23,1.68,1.55),(.12,.07,1.019),58),
 ((.465,2.272,1.348),(-.18,.26,1.01),49),
 ((-.59,-.072,1.18),(.7,.18,.934),20),
 ((-.447,-2.10,1.27),(.17,.10,.972),39),
 ((2.93,1.35,.819),(2.15,.61,.706),56),
 ((-3.233,1.577,1.087),(-2.04,.55,.82),57)]
def norm(x):return x/np.linalg.norm(x)
def cam(i):
    eye,aim,f=CLOSE[i]
    front=norm(np.array(aim)-eye);right=norm(np.cross(front,[0.,0.,1.]))
    T=np.eye(4);T[:3,:3]=np.stack([right,np.cross(front,right),front],axis=1)
    T[:3,3]=eye
    return T,f
def gpu(a):return torch.as_tensor(a,device='cuda',dtype=torch.float32).contiguous()
@torch.no_grad()
def render(tag):
    begin=time.time();name='lane' if tag=='gslane' else 'arc'
    root=Path('plates')/name
    meta=json.loads((root/'cams.json').read_text())
    m=np.load('../capture37/out/gs-lane-sky/model.npz' if name=='lane' else 'from37/out/gs-sky/model.npz')
    xyz,scale,quat,opacity,color=[gpu(m[k])for k in ['xyz','scale','rotation','opacity','color']]
    if scale.ndim==1:scale=scale[:,None].expand(-1,3).contiguous()
    quat=torch.nn.functional.normalize(quat,dim=1)
    dest=Path('observers')/tag;dest.mkdir(parents=True,exist_ok=True)
    data=[]
    for i in range(6):
        j=[1,2,4,5,1,3][i] if tag=='gscab' else i
        station=meta[j]['station']
        base=np.load(f'../unify43/out/{name}/{station:02}.npz')
        # Both car poses express OpenCV camera-to-object transforms.
        ref=np.asarray(meta[j]['mat'])@np.diag([1,-1,-1,1])
        w,h=1440,810
        if tag=='gscab':
            target,f=cam(i)
            K=np.array([[w*f/36,0,w/2],[0,w*f/36,h/2],[0,0,1.]])
        else:
            target=ref;K=np.array([[2.,0,-80.],[0,2.,-390.],[0,0,1.]])@base['K']
        view=np.linalg.inv(target)@ref@base['T']
        # Cull splats inside the car or closer than its far edge.
        depth=3.6 if tag=='gscab' else .35
        col,a,_=gsplat.rasterization(xyz,quat,scale,opacity,color,gpu(view)[None],gpu(K)[None],
            width=w,height=h,packed=False,near_plane=depth,far_plane=120.,rasterize_mode='antialiased')
        rgb=col[0].cpu().numpy();alpha=a[0].cpu().numpy().clip(0,1)
        if tag!='gscab':
            # Restore the trained sky only where the sky model carries opacity.
            fallback=np.array(Image.open(root/f'{i+1}-street.png').convert('RGB'))/255.
            alpha0=np.asarray(Image.fromarray(base['alpha'][195:600,40:760]).resize((w,h)))[...,None]
            # Low support pixels blend towards the earlier trained sky composite.
            weight=np.minimum(1.,alpha/.96)*np.clip(alpha0/.9,0.,1.)
            rgb=weight*(rgb/np.maximum(alpha,.001))+(1.-weight)*fallback
            alpha[:]=1.
        else:
            rgb=rgb/np.maximum(alpha,.001)
            alpha=np.clip((alpha-.15)/.7,0.,1.)
        out=np.dstack([rgb,alpha]);Image.fromarray((np.clip(out,0,1)*255+.5).astype('uint8')).save(dest/f'{i+1}.png')
        data.append(dict(station=station,eye=target[:3,3].tolist(),view=view.tolist(),K=K.tolist(),near=depth,
           displacement=float(np.linalg.norm(ref[:3,3]-target[:3,3])),support=float(alpha.mean()),
           gaussians=len(xyz),gsplat=str(getattr(gsplat,'__version__','local')),torch=str(torch.__version__),
           seconds=time.time()-begin))
        print(i,station,data[-1]['support'],flush=True)
    (dest/'cameras.json').write_text(json.dumps(data,indent=1)+'\n')
if __name__=='__main__':render(sys.argv[1])
