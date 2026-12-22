"""Per-request hook on a dedicated unsharded MiniMax H3 QKV projection."""
from pathlib import Path
import hashlib,json,runpy,numpy as np,torch
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def setup(path):
    req=json.loads(path.read_text())
    op=path.parent/Path(req['map']).with_suffix('.py')
    data=op.with_suffix('.attn.npz')
    if not op.exists() and not data.exists():return None
    return Controller(op,data,path.parent.parent/'logs'/(req['name']+'.jsonl'))
class Controller:
    def __init__(self,op,data,log):
        self.op=runpy.run_path(str(op))['edit']
        self.handles=[];self.log=log
        self.meta=dict(program=sha(op),state=sha(data),interface=sha(Path(__file__)))
        with np.load(data,allow_pickle=False) as z:self.z={k:torch.from_numpy(z[k].copy()) for k in z.files}
    def close(self):
        for h in self.handles:h.remove()
        self.handles=[]
    def begin(self,model,pos,step):
        self.close()
        self.step=int(step);self.pos=pos.reshape(-1).long()
        assert len(self.pos)==32256 and len(model.blocks)==50
        if 2<=self.step<=12:
            for layer in (12,24,36):
                attn=model.blocks[layer].attn
                assert attn.tp_size==1
                self.handles.append(attn.qkv_proj.register_forward_hook(self.hook(layer,attn.head_dim)))
    def hook(self,layer,dim):
        def apply(mod,inputs,out):
            buf=out[0]
            assert buf.ndim==2 and buf.shape[1]%(3*dim)==0
            for k,v in self.z.items():self.z[k]=v.to(buf.device)
            z=self.z;pos=self.pos.to(buf.device)
            d=buf.shape[1]//3
            rows=pos[z['rows']]
            before=buf.index_select(0,rows)
            x=before[:,2*d:].float().reshape(len(rows),-1,dim)
            taps=buf[:,2*d:].index_select(0,pos[z['peer'].flatten()]).float().reshape(len(rows),4,-1,dim)
            prev=(taps*z['weight'][:,:,None,None]).sum(1)
            other=buf[:,2*d:].index_select(0,pos[z['other']]).float().reshape_as(x)
            y=self.op(x,prev,other,z,self.step,layer).reshape(len(rows),d).to(buf.dtype)
            # Only update the V slice. Avoid cloning the entire fused projection.
            buf[:,2*d:].index_copy_(0,rows,y)
            qk=torch.equal(buf[:,:2*d].index_select(0,rows),before[:,:2*d])
            change=y.float()-before[:,2*d:].float()
            rms=change.square().mean(1).sqrt()
            rel=change.norm(dim=1)/x.flatten(1).norm(dim=1).clamp_min(1e-6)
            assert qk and torch.isfinite(y).all() and rel.max()<1.
            active=(rms>0)
            mark=z['stamp']
            stat=dict(event='value_edit',**self.meta,step=self.step,layer=layer,
                 shape=list(buf.shape),head_dim=dim,qk_unchanged=qk,changed=int(active.sum()),
                 early=int((active&(mark>=31)&(mark<=38)).sum()),
                 landing=int((active&(mark>=38)&(mark<=55)).sum()),
                 by_part=[int((active&(z['part']==p)).sum()) for p in range(6)],
                 maximum_relative=float(rel.max()),rms=float(rms.square().mean().sqrt()))
            with self.log.open('a') as fp:print(json.dumps(stat),file=fp)
            return out
        return apply
