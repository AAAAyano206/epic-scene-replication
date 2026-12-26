"""R45. Estimate the *variable* part of source illumination, then swap that part.
The DC contains baked-in light. Its absolute diffuse/specular separation cannot
be identified from these views. This is a bounded radiance-field inversion.
"""
from street import *
import radiance
from scipy.spatial import cKDTree
from torch.nn import functional as F

def unit(a):return F.normalize(a,dim=-1)
def norm(x,op):
    # Weighted PCA on the visible shell, not on a bounding box.
    pts=x[op>.27].astype('d');tree=cKDTree(pts)
    out=[]
    for b in np.array_split(x,20):
        d,idx=tree.query(b,80,workers=3)
        p=pts[idx];w=1./(.001+d**2);w=w/w.sum(1,keepdims=True)
        p-=np.sum(p*w[...,None],1,keepdims=True)
        out.append(np.linalg.eigh((p*w[...,None]).transpose(0,2,1)@p)[1][:,:,0])
    return gpu(np.concatenate(out))
def classify(x,dc):
    u,y,z=x.unbind(1);lum=t.sigmoid(dc).mean(1)
    tire=(((z.abs()-1.37)**2+(y-.316)**2<.34**2)&(u.abs()>.61)).float()
    bright=((lum-.36)*3.).clamp(0,1)
    metal=((lum-.21)*3.).clamp(0,1)*tire
    rubber=tire-metal;silver=.42*bright*(1-tire)
    return t.stack([1-tire-silver,silver,metal,rubber],1)
def bounce(n,v):
    dot=(n*v).sum(1,keepdims=True)
    return dot.abs().clamp(.05,1.),2*dot*n-v
def factor(w,mu,lut):
    # The response is modulated by a small material-class transfer fraction.
    i=t.round((mu[:,0]-.05)*100).long().clamp(0,95)
    return (lut[:,i,:].permute(1,0,2)*w[:,:,None]*gpu([1,.6,.8,.038])[None,:,None]).sum(1)
def net():
    l=t.nn
    return l.Sequential(l.Linear(9,64),l.SiLU(),l.Linear(64,64),l.SiLU(),l.Linear(64,3),l.Tanh()).cuda()
def basis(f,d):
    return f(t.cat([d,d*d,d*d.roll(1,1)],1))*.32
def inverse(c,n,w,table,links,steps):
    # Fit source directional reflectance residuals decoded from the trained
    # 3DGS and actual training camera centres. Never read a held-out image.
    x,r,_,alpha,dc,sh=c;f=net()
    opt=t.optim.AdamW(f.parameters(),lr=.003)
    centers=gpu(links['pose'][links['train'],:3,3])
    valid=t.where(alpha>.25)[0];hist=[]
    for j in range(steps):
        ii=valid[t.randint(len(valid),(8192,),device='cuda')]
        p=centers[t.randint(len(centers),(len(ii),),device='cuda')]
        view=unit(p-x[ii]);mu,d=bounce(n[ii],view)
        direct=(sh[:,ii,:]*unit(p).T[:,:,None]).sum(0)
        target=(dc[ii]+direct).sigmoid().pow(2.2)-dc[ii].sigmoid().pow(2.2)
        prior=factor(w[ii],mu,table);pred=basis(f,d)*prior
        facing=((view*unit(x[ii]-gpu([0,.6,0]))).sum(1,keepdims=True)>0)
        loss=(t.sqrt((pred-target)**2+1.e-5)*facing).mean()
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if j%100==0 or j==steps-1:hist.append([j+1,float(loss.detach())])
    return f,hist
def field(q,V):
    origin=(V[:3,3]+.73*V[:3,1]).cpu().numpy()
    return radiance._build_env(q['rgb'],q['alpha'],q['depth'],q['K'],q['T'],center=origin)
def sample(env,d):
    m=cv.GaussianBlur(env**2.2,(0,0),1.25)
    img=gpu(m).permute(2,0,1)[None]
    grid=t.stack([t.atan2(d[:,0],d[:,2])/np.pi,2*t.asin(d[:,1].clamp(-1,1))/np.pi],-1)
    return F.grid_sample(img,grid[None,None],padding_mode='border',align_corners=False)[0,:,0,:].T
def change(c,n,w,V,env,f,lut,strength=.81):
    x=c[0];R=V[:3,:3];p=x@R.T+V[:3,3]
    mu,d=bounce(n@R.T,unit(-p));L=sample(env,d)
    rho=factor(w,mu,lut)
    lit=(L-(gpu(env)**2.2).mean((0,1)))-basis(f,d@R)
    base=shade(None,c,V,None)
    delta=strength*rho*lit
    limit=.005+.39*base.pow(2.2)
    new=(base.pow(2.2)+limit*t.tanh(delta/limit)).clamp(0.,1.).pow(1/2.2)
    return new,base
def run(car,street,dest):
    start=time.time();t.manual_seed(445)
    xyz,op,g,c=scene(car,street)
    n=norm(xyz,op);w=classify(c[0],c[4]);tab=np.load('response.npz')
    f,hist=inverse(c,n,w,gpu(tab['neural']),np.load('cache/pts.npz'),850)
    dest.mkdir(exist_ok=True,parents=True)
    t.save({'normal':n,'state':f.state_dict()},dest/'light.pt')
    print('fit',hist[-1],time.time()-start)
    with t.no_grad():
        for key in ['physical','neural']:
            path=dest/key;path.mkdir(exist_ok=True);res=[]
            for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
                q,V,K,vis=frame(i,a,g,street,xyz,op);env,seen=field(q,V)
                col,base=change(c,n,w,V,env,f,gpu(tab[key]))
                im,m,d=draw(c,V,K,col)
                old=draw(c,V,K,base)[0];s=m[...,0]>.5
                out=blend(q['rgb'],im,m,vis)
                row=stat(i,a,m,d,vis,q)
                row.update(observed=seen.mean(),mean_change=float(255*abs(im-old)[s].mean()))
                res.append(row);savepng(path/f'{j:02}.png',out)
            (path/'report.json').write_text(json.dumps(dict(frames=res,fit=hist,elapsed=time.time()-start),indent=1)+'\n')
    print('done',time.time()-start)
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
