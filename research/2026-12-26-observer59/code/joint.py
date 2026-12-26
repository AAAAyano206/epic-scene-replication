"""R68: joint surface prior and observation trust. No RGB from a target test view."""
from project import *
import transfer,hashlib
class WeightNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.score=nn.Sequential(nn.Linear(20,48),nn.SiLU(),nn.Linear(48,24),nn.SiLU(),nn.Linear(24,1))
        self.keep=nn.Sequential(nn.Linear(17,32),nn.SiLU(),nn.Linear(32,1))
    def forward(self,feat,col,cost,valid,base):
        logit=self.score(feat).squeeze(-1)-cost*2
        score=logit.masked_fill(~valid,-1e4).softmax(-1)
        result=(col*score[...,None]).sum(1)
        std=(((col-result[:,None]).square()*score[...,None]).sum(1)+1e-6).sqrt()
        weight=valid.float().mean(1,keepdim=True)
        support=score.amax(-1,keepdim=True)
        inp=t.cat([base,result-base,std,feat[:,0,9:15],weight,support],1)
        confidence=self.keep(inp).sigmoid()*valid.any(1)[:,None]
        return base+(result-base)*confidence,confidence

def run(street,guard=''):
    start=time.time();road=ROOT/'out'/street
    xyz,op,g,c=scene(CAR,road);x=c[0]
    obs,dirs,valid,err,n,part=t.load('out/data.pt',weights_only=True)
    labels=F.one_hot(part,6).float()
    os.chdir(ROOT);bundle=load_sources(CAR,c);os.chdir(HOME)
    ids=t.where((valid.sum(1)>=6)&(part>0))[0]
    net,partloss=transfer.fit(obs[ids],x[ids],n[ids],dirs[ids],valid[ids],part[ids],c[4].sigmoid()[ids])
    t.manual_seed(680)
    @t.no_grad()
    def frame_data(V,K,w,h):
        prior=shade(None,c,V,K);prior[ids]=net(t.arange(len(ids),device='cuda'),directions(x,V)[ids])
        rgb,m=raster(*c[:4],t.cat([prior,labels],-1),V,K,w,h,mode='RGB+ED')
        return rgb[...,:3],m,rgb[...,-1],rgb[...,3:-1]/m.clamp_min(.001)
    idx,(poses,ks,depth,tex)=bundle
    batch=[]
    for j in range(1,len(idx),2):
        V,K=poses[j],ks[j];buf=frame_data(V,K,640,480)
        s=t.where(buf[1][:,:,0]>.72)
        if len(s[0])<512:continue
        rnd=t.randint(0,len(s[0]),(4096,),device='cuda');sub=tuple(v[rnd]for v in s)
        y,xp=sub
        ref=read(tex[j:j+1],(t.stack([xp+.5,y+.5],-1)/gpu([320,240])-1)[None])[0]
        vals=sample(bundle,V,K,buf,sub,exclude=j)
        ok=(ref[:,3]>.98)&(vals[3].sum(1)>=2)
        batch.append(tuple(v[ok]for v in (*vals,ref[:,:3])))
    *inputs,ref=[t.cat(v)for v in zip(*batch)]
    gate=WeightNet().cuda();opt=t.optim.AdamW(gate.parameters(),lr=.003)
    pairs=[];trace=[]
    for step in range(1450):
        ix=t.randint(0,len(ref),(2048,),device='cuda')
        pred,w=gate(*(v[ix]for v in inputs))
        loss=(pred-ref[ix]).abs().mean()
        opt.zero_grad();loss.backward();opt.step()
        if step%200==0 or step==1449:trace.append([step+1,float(loss.detach()),float(w.detach().mean())])
    gate.eval()
    names=['repeat','guard'] if guard else ['paired','joint']
    if guard=='paint':names=['identity','paint']
    folders=[HOME/'out'/(name+street) for name in names]
    for folder in folders:folder.mkdir(exist_ok=True)
    @t.no_grad()
    def predict(V,K,w,h):
        buf=frame_data(V,K,w,h);raw,m,dep,parts=buf;im=raw.clone()
        y,xp=t.where(m[...,0]>.10)
        avg=t.zeros(6,device='cuda');count=avg.clone()
        for sy,sx in zip(y.split(16384),xp.split(16384)):
            v=sample(bundle,V,K,buf,(sy,sx));pred,amount=gate(*v)
            if guard:
                # Let the decoder change only paint and glass. Protect all
                # mixed boundary pixels with any significant rigid contribution.
                region=parts[sy,sx]
                permitted=region[:,1:2] if guard=='paint' else region[:,1:3]
                keep=(permitted.sum(1,keepdim=True)>.95).float()
                amount=amount*keep
                pred=t.where(keep.bool(),pred,v[-1])
            im[sy,sx]=pred*m[sy,sx]
            avg+=(amount*parts[sy,sx]).sum(0);count+=parts[sy,sx].sum(0)
        return [raw,im],m,dep,parts,(avg/count.clamp_min(1)).cpu().tolist()
    tests=[[],[]];shots=[]
    L=np.load(ROOT/'cache/pts.npz')
    for i in L['test']:
        V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
        outputs,m,dep,parts,w=predict(V,K,640,480)
        ref=gpu(np.array(Image.open(ROOT/'cache'/('%03d.png'%i))))/255.
        mask=ref[...,3]>.5
        group=parts.argmax(-1);sel=mask&(m[...,0]>.5)
        for a,out in enumerate(outputs):
            e=(ref[...,:3]*ref[...,3:]-out).abs().mean(-1)*255
            mets=[dict(n=int((sel&(group==j)).sum()),mae=float(e[sel&(group==j)].mean()) if (sel&(group==j)).any() else None) for j in range(6)]
            tests[a].append(dict(index=int(i),masked_mae=float(e[mask].mean()),parts=mets))
            savepng(folders[a]/('test-%02d.png'%i),out.cpu().numpy())
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        outputs,m,dep,_,confidence=predict(V,K,800,600)
        m=m.cpu().numpy();dep=dep.cpu().numpy()
        bg=cv.imread(str(HOME/'out'/(street+'wide')/'pred'/('%02d.png'%i)))[:,:,::-1]/255.
        sh=stat(i,a,m,dep,vis,q);sh['mask_id']=hashlib.sha256((m>.5).tobytes()).hexdigest()
        sh['joint_mean_weight']=confidence;shots.append(sh)
        for dest,im in zip(folders,outputs):
            savepng(dest/('%02d.png'%j),blend(bg,im.cpu().numpy(),m,vis))
    for j,folder in enumerate(folders):
        data=dict(mode=names[j],street=street,tests=tests[j],shots=shots,
            trace=dict(parts=partloss,gate=trace if j else [],training_rays=len(inputs[0])),seconds=round(time.time()-start,2))
        (folder/'scores.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
        print(folder.name,np.mean([i['masked_mae'] for i in tests[j]]))
if __name__=='__main__':run(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else '')
