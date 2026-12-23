"""Train aggregate-only photometric transfer. No source photographs enter the network."""
from pathlib import Path
import json,sys,time,hashlib
import torch,numpy as np
from torch import nn
torch.manual_seed(260712)
torch.set_num_threads(1)
d=Path(sys.argv[1]);mode=sys.argv[2];out=Path(sys.argv[3]);out.mkdir(exist_ok=True,parents=True)
start=time.time()
data=json.loads(d.read_text())
def training():
    rows=[]
    for c in range(1,5):
        for g in range(2):
            photos=np.array([r['luma']for r in data['real'] if r['group']==c and r['normal']==g and r['hold']==0])
            y=np.median(photos,0)
            x=np.array(data['source'][f'{c}-{g}-0']['luma'])
            rows.extend([[c,g,a,b]for a,b in zip(x,y)])
    return torch.tensor(rows,device='cuda',dtype=torch.float32).t()
def features(c,g,x):
    z=x/128.-.65
    if mode=='exposure':return torch.stack([z],1)
    one=torch.nn.functional.one_hot(c.long()-1,4).float()
    if mode=='material':g=g*0+.5
    return torch.cat([z[:,None],one,one*(g[:,None]-.5),one*z[:,None]],1)
def net():
    if mode=='exposure':return nn.Linear(1,1)
    return nn.Sequential(nn.Linear(13,24),nn.SiLU(),nn.Linear(24,12),nn.SiLU(),nn.Linear(12,1))
model=net().cuda()
bounds=torch.tensor([13.,24.,17.,29.],device='cuda')
def predict(c,g,x):
    b=18 if mode=='exposure' else bounds[c.long()-1]
    return b*torch.tanh(model(features(c,g,x)).flatten())
def fit():
    c,g,x,y=training()
    opt=torch.optim.AdamW(model.parameters(),lr=.009)
    log=[]
    for k in range(650):
        delta=predict(c,g,x)
        yp=x+delta
        residual=yp-y
        # Use robust location plus a centered distribution objective to avoid an exposure-only fit.
        shape=residual.reshape(8,-1)
        shape=shape-shape.mean(1,keepdim=True)
        cost=torch.sqrt(residual.square()+36).mean()+.36*torch.sqrt(shape.square()+25).mean()+.009*delta.square().mean()
        # Penalize reversals or excessive contrast from transfer curves.
        tt=torch.cat([predict(c,g,x+2),predict(c,g,x-2)])
        slope=(tt[:len(x)]-tt[len(x):])/4
        cost=cost+6*torch.relu(slope.abs()-.42).square().mean()+.65*slope.square().mean()
        if mode=='monotone':
            # Regularize the unsampled dynamic range, not only the 520 observed knots.
            vc,vg,vx=torch.meshgrid(torch.arange(1.,5.,device="cuda"),torch.linspace(0.,1.,7,device="cuda"),torch.linspace(0.,255.,65,device="cuda"),indexing="ij")
            vv=predict(vc.flatten(),vg.flatten(),vx.flatten()).reshape(4,7,65)
            derivative=torch.diff(vv,dim=2)/(255./64)
            excess=torch.relu(derivative.abs()-.30).square()
            angle=torch.diff(vv,dim=1)
            cost=cost+50*excess.mean()+6*excess.amax()+.03*angle.square().mean()+.012*vv[:,:,0].square().mean()
        opt.zero_grad();cost.backward();opt.step()
        if k%100==0 or k==649:log.append(round(float(cost.detach()),5))
    with torch.no_grad():
        c,g,x=torch.meshgrid(torch.arange(1,5,device='cuda',dtype=torch.float32),torch.linspace(0,1,33,device='cuda'),torch.arange(256,device='cuda',dtype=torch.float32),indexing='ij')
        lut=predict(c.float().flatten(),g.flatten(),x.float().flatten()).reshape(4,33,256).cpu().numpy()
        torch.save(model.cpu().state_dict(),out/(mode+'.pt'))
        np.save(out/(mode+'.npy'),lut)
        record={'variant':mode,'input_hash':hashlib.sha256(d.read_bytes()).hexdigest(),'loss':log,'seed':260712,'steps':650,'gpu':torch.cuda.get_device_name(0),'train_s':time.time()-start,'torch':str(torch.__version__),'min_slope':float(1+np.diff(lut).min()),'max_slope':float(1+np.diff(lut).max()),'median_delta_at_luma_50':lut[:,16,50].tolist()}
        (out/(mode+'.json')).write_text(json.dumps(record,indent=2)+'\n')
        print(record,flush=True)
fit()
