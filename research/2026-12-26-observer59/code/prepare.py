"""Sample real rays at fixed surface IDs. The six test photos never enter this pass."""
import sys,os,time,json
from pathlib import Path
HOME=Path.cwd()
ROOT=(HOME/'../unify43').resolve()
sys.path.append(str(ROOT/'code'))
from surface import *
import world,regions

CAR=HOME/'out/carlo'
ROAD=ROOT/'out/arc'
def directions(x,V):
    return unit((-V[:3,3]@V[:3,:3])[None]-x)
@t.no_grad()
def prepare():
    start=time.time()
    xyz,op,g,c=scene(CAR,ROAD)
    x=c[0];dc=c[4].sigmoid()
    t.manual_seed(591)
    lab=regions.parts(xyz,dc.cpu().numpy())
    os.chdir(ROOT)
    indices,(poses,ks,depth,tex)=load_sources(CAR,c)
    os.chdir(HOME)
    assert len(indices)==113
    origins=-(poses[:,:3,3,None]*poses[:,:3,:3]).sum(1)
    data=[]
    for p in x.split(5500):
        view=unit(origins[:,None]-p[None])
        eye=p[None]@poses[:,:3,:3].transpose(1,2)+poses[:,:3,3][:,None]
        pr=eye@ks.transpose(1,2)
        uv=pr[:,:,:2]/pr[:,:,2:].clamp_min(.05)/gpu([320,240])-1
        z,alpha=read(depth,uv).unbind(-1);rgba=read(tex,uv)
        err=(z-eye[:,:,2]).abs()
        ok=(eye[:,:,2]>.1)&(rgba[:,:,3]>.98)&(alpha>.83)&(err<.038)
        score=ok.float()+.5*t.rand_like(z)-.2*err.clamp(0,1)
        sel=score.topk(20,dim=0).indices;rows=t.arange(len(p),device=x.device)[None]
        data.append(tuple(a[sel,rows].transpose(0,1).contiguous() for a in (rgba[:,:,:3],view,ok,err)))
    obs,dirs,valid,err=[t.cat(a) for a in zip(*data)]
    n=norm(xyz,op)
    n=t.where(((dirs*valid[...,None]).sum(1)*n).sum(-1,keepdim=True)<0,-n,n)
    print('measured',valid.sum().item(),time.time()-start,flush=True)
    t.save((obs,dirs,valid,err,n,t.as_tensor(lab,device='cuda').long()),'out/data.pt')
    visible=[];cameras=[]
    for i,a in zip(STATIONS,ANGLES):
        q,V,K,shadow=frame(i,a,g,ROAD,xyz,op)
        y,m=raster(*c[:4],dc,V,K,800,600,mode='RGB+ED')
        cam=x@V[:3,:3].T+V[:3,3];proj=cam@K.T
        uv=proj[:,:2]/proj[:,2:].clamp_min(.05)/gpu([400,300])-1
        z,alpha=read(t.cat([y[...,3:],m],-1).permute(2,0,1)[None],uv[None])[0].unbind(-1)
        show=(cam[:,2]>.1)&(alpha>.60)&((z-cam[:,2]).abs()<.038)&(c[3]>.13)
        visible.append(show.cpu().numpy());cameras.append(V.cpu().numpy())
    report=world.build('2024_08_13_11_04_34',xyz,np.stack(visible),lab,np.stack(cameras))
    report['capture_stats']={'parts':np.bincount(lab).tolist(),'rays':int(valid.sum()),
        'usable':np.bincount(lab[(valid.sum(1)>=6).cpu().numpy()],minlength=6).tolist(),
        'train_ids':indices.tolist(),'seconds':round(time.time()-start,3)}
    Path('out/visibility.json').write_text(json.dumps(report,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    print(report['capture_stats']['usable'])
if __name__=='__main__':prepare()
