"""Calibrate colour transfer on a controlled miniature, not on the full-size sedan."""
from pathlib import Path
import torch as t,numpy as np,json,cv2 as cv,time,sys,hashlib
from torch import nn
from torch.nn import functional as F
from itertools import chain
def get(light,id):
    f=Path('raw/Lights/%03d/obj_masked_thumbnail/%s.png'%(light,id))
    im=cv.imread(str(f),-1)
    return t.tensor(im[:,:,[2,1,0,3]].copy(),device='cuda',dtype=t.float32).permute(2,0,1)/255.
def run(target,control=False):
    start=time.time();t.manual_seed(640);out=Path('out')/(('line' if control else 'illum')+str(target));out.mkdir(exist_ok=True)
    training=['CA2','CE2','CF1','NA1','ND2','NF2']
    test=['CB2','CB8','CD1','NB1','NC2','NE1']
    assert not set(test)&set(training)
    src=[i for i in [1,4,7,10]if i!=target]
    def source(id):
        images=[get(k,id)for k in src]
        return t.cat([im[:3]for im in images]),images[0][3:4]
    xx,yy=[],[]
    for name in training:
        im,m=source(name);ref=get(target,name)
        ok=(m[0]>.98)&(ref[3]>.98)
        xx.append(im[:,ok].T);yy.append(ref[:3,ok].T)
    x=t.cat(xx);y=t.cat(yy)
    gain=(x[:,:3]*y).sum(0)/x[:,:3].square().sum(0).clamp_min(.01)
    if control:
        design=t.cat([x,t.ones_like(x[:,:1])],1)
        weights=t.linalg.lstsq(design,y).solution
    net=nn.Sequential(nn.Linear(9,48),nn.SiLU(),nn.Linear(48,48),nn.SiLU(),nn.Linear(48,3)).cuda()
    opt=t.optim.AdamW(net.parameters(),lr=.004)
    def predict(p):
        if control:return (p@weights[:-1]+weights[-1]).clamp(0,1)
        return (p[:,:3]*gain+net(p)).clamp(0,1)
    for step in range(0 if control else 900):
        ids=t.randint(len(y),(8192,),device='cuda')
        diff=predict(x[ids])-y[ids]
        loss=(diff.abs()+.6*diff.square()).mean()
        opt.zero_grad();loss.backward();opt.step()
    rows=[]
    with t.no_grad():
        for j,name in enumerate(test,1):
            im,m=source(name);h,w=im.shape[1:];p=im.reshape(9,-1).T
            pred=predict(p).T.reshape(3,h,w)*m
            simple=(p[:,:3]*gain).T.reshape(3,h,w).clamp(0,1)*m
            for img,s in ([(pred,'')] if control else [(pred,''),(simple,'test-')]):
                cv.imwrite(str(out/(s+'%02d.png'%j)),(img.permute(1,2,0).cpu().numpy()[:,:,::-1]*255).round().astype('uint8'))
            ref=get(target,name);ok=(m[0]>.98)&(ref[3]>.98)
            def err(a):return float((a[:3,ok]-ref[:3,ok]).abs().mean()*255)
            rows.append(dict(station=name,pixels=int(ok.sum()),base=err(simple),learned=err(pred)))
    data=dict(affine=control,inputs=src,target=target,train=training,test=rows,gain=gain.cpu().tolist(),seconds=round(time.time()-start,2))
    (out/'scores.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    print(target,[np.mean([i[k]for i in rows])for k in ['base','learned']])
if __name__=='__main__':run(int(sys.argv[1]),sys.argv[2:]==["linear"])
