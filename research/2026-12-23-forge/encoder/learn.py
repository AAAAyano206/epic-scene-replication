"""Fit a small spatial risk encoder on earlier H3 errors, never the evaluated takes."""
import sys,json,hashlib
from pathlib import Path
import cv2 as cv,numpy as np,torch
from torch import nn
from torch.nn import functional as F
torch.manual_seed(20261223);torch.set_num_threads(2);cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]; E=D/'evidence'; B=D.parent/'2026-12-23-rebar'
s=np.genfromtxt(D.parent/'2026-12-23-spindle/free/evidence/states.csv',delimiter=',',names=True)
def features(n,root,bank):
    # 4x4 pooling before training, five 120 Hz ticks per 24 fps exposure.
    z=np.load(bank)
    fields=[]
    for k in ('identity','contact','damage'):
        a=z[k][:96].reshape(96,64,4,112,4)
        fields.append(a.max((2,4)).astype('f')/255)
    ids,contacts,edges=fields
    def scale(a):return np.pad(cv.resize(a.astype('f'),(112,52),interpolation=cv.INTER_AREA),((6,6),(0,0)))
    other=[]
    for i in range(96):
        tag,part,depth,vis=cv.split(cv.imread(str(root/n/f'{n}-{i:03}.png'),-1))
        car=scale(tag==1);t=s[max(0,i*5-2):i*5+3]
        force=max(float(t['n'+str(k)].max()) for k in range(4))
        plastic=max(float(t['p'+str(k)].max()) for k in range(4))
        other.append([car,scale(tag==2),scale(depth/255),scale((tag==1)&(part>128)),
                      car*t['door'][-1]/.20,car*plastic/.12,contacts[i]*min(force/40000,1),
                      car*np.sin(t['roll'][0]),car*np.cos(t['roll'][0])])
    return torch.tensor(np.concatenate([np.stack(fields,1),np.array(other),np.diff(ids,axis=0,prepend=ids[:1])[:,None]],1),dtype=torch.float32)
def target():
    vs=[cv.VideoCapture(str(B/'outputs'/(n+'.mp4'))) for n in ('nested','loose','locked')]
    err=[]
    for i in range(96):
        ref,lo,hi=[cv.cvtColor(v.read()[1],cv.COLOR_BGR2GRAY).astype('f') for v in vs]
        # This is discrepancy, not a photorealism or physical correctness label.
        e=(np.abs(lo-ref)+np.abs(hi-ref)+np.abs(lo-hi))/3
        err.append(np.pad(cv.resize(e,(112,52),interpolation=cv.INTER_AREA),((6,6),(0,0))))
    return (torch.tensor(np.array(err))[:,None]/36).clamp(0,1)
def main(root):
    x=features('nested',root,B/'evidence/control.npz');y=target()
    test=features('support',root,E/'base.npz')
    val=list(range(31,52));train=[i for i in range(96) if i<26 or i>=57]
    net=nn.Sequential(nn.Conv2d(x.shape[1],16,3,padding=1),nn.SiLU(),nn.Conv2d(16,8,3,padding=1),nn.SiLU(),nn.Conv2d(8,1,1),nn.Sigmoid())
    opt=torch.optim.AdamW(net.parameters(),lr=.008)
    for i in range(180):
        idx=torch.tensor(train)[torch.randint(len(train),(8,))]
        out=net(x[idx]);loss=((out-y[idx]).square()*(1+3*x[idx,:1]+3*x[idx,1:2])).mean()
        opt.zero_grad();loss.backward();opt.step()
    with torch.no_grad():
        metrics={}
        for name,xx in [('full',x),('no-events',x.clone()),('no-memory',x.clone())]:
            if name=='no-events':xx[:,[1,9]]=0
            if name=='no-memory':xx[:,7:9]=0
            er=(net(xx[val])-y[val]).abs()
            metrics[name]=float(er[x[val,:1]>.5].mean())
        metrics['constant']=float((y[val]-y[train][x[train,:1]>.5].mean()).abs()[x[val,:1]>.5].mean())
        pred=net(test)
        risk=F.interpolate(pred,size=(256,448),mode='bilinear',align_corners=False).numpy()[:,0]
        risk=np.pad(risk,((0,11),(0,0),(0,0)),mode='edge')
        p=dict(np.load(E/'base.npz'))
        # Keep original event and identity streams unchanged; only alter protection weights.
        f=p['identity'].astype('f')/255
        w=np.clip((risk-.14)*1.55,0,1)*f
        new=np.maximum(w,p['damage'].astype('f')/255)
        metrics.update(added_mean=float((new-p['damage']/255).mean()),params=sum(t.numel() for t in net.parameters()),seed=20261223,val=val,train=train)
        p['damage']=np.rint(new*255).astype('uint8')
        np.savez_compressed(E/'learned.npz',**p)
        np.savez_compressed(E/'weights.npz',**{k:v.numpy() for k,v in net.state_dict().items()})
        (E/'fit.json').write_text(json.dumps(metrics,indent=2)+'\n')
        print(metrics)
if __name__=='__main__':main(Path(sys.argv[1]))
