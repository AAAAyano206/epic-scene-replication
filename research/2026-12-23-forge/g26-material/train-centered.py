"""Learn a monotone, zero-intercept contrast residual in relative luminance coordinates."""
from pathlib import Path
import sys,time,hashlib,json
import numpy as np, torch
from torch import nn
torch.manual_seed(260713);torch.set_num_threads(1)
start=time.time();src=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
data=json.loads(src.read_text())
def center(a):return a-a[...,32:33]
xx=[];yy=[];ids=[]
for c in range(1,5):
    real=np.asarray([t['luma'] for t in data['real'] if t['group']==c and not t['hold']])
    target=np.median(center(real),axis=0)
    for g in range(2):
        a=np.asarray(data['source'][f'{c}-{g}-0']['luma'])
        xx.append(center(a));yy.append(target);ids.append(c-1)
x=torch.tensor(np.asarray(xx),device='cuda',dtype=torch.float32)
y=torch.tensor(np.asarray(yy),device='cuda',dtype=torch.float32)
group=torch.tensor(ids,device='cuda')
# Per-class derivatives on [-255..255], each recovered from knots with 8-code spacing.
theta=nn.Parameter(torch.zeros((4,1,65),device='cuda'))
cap=torch.tensor([5.,5.,6.,11.],device='cuda')[:,None]
def curves():
    grad=.38*torch.tanh(torch.nn.functional.interpolate(theta,510,mode='linear',align_corners=True)[:,0,:])
    integral=torch.cat([torch.zeros((4,1),device='cuda'),torch.cumsum(grad,1)],1)
    return cap*torch.tanh((integral-integral[:,255:256])/cap)
opt=torch.optim.AdamW([theta],lr=.065)
losses=[]
for t in range(500):
    lut=curves();u=x+255;l=u.long().clamp(0,509);f=u-l
    pred=x+lut[group[:,None],l]*(1-f)+lut[group[:,None],l+1]*f
    loss=torch.sqrt((pred-y).square()+1.).mean()+.1*torch.diff(theta,dim=2).square().mean()+.008*lut.square().mean()
    opt.zero_grad();loss.backward();opt.step()
    if t%50==0 or t==499:losses.append(float(loss.detach()))
lut=curves().detach().cpu().numpy()
slopes=1+np.diff(lut,axis=1)
assert np.all(lut[:,255]==0) and slopes.min()>.619
np.save(out/'centered.npy',lut);np.save(out/'centered-knots.npy',theta.detach().cpu().numpy())
record={'reference':hashlib.sha256(src.read_bytes()).hexdigest(),'seed':260713,'gpu':torch.cuda.get_device_name(0),'torch':str(torch.__version__),'steps':500,'training_seconds':time.time()-start,'bounds_luma':cap.cpu().flatten().tolist(),'min_slope':float(slopes.min()),'max_slope':float(slopes.max()),'at_median':lut[:,255].tolist(),'loss':losses}
(out/'centered.json').write_text(json.dumps(record,indent=2)+'\n');print(record)
