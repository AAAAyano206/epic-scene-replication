"""Temporary hooks on real attention outputs, before residual gating. One job per worker."""
from pathlib import Path
import os,json,hashlib,runpy
import torch,numpy as np

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def setup(path):
    spec=json.loads(path.read_text())
    op=path.parent/Path(spec['map']).with_suffix('.py')
    data=op.with_suffix('.attn.npz')
    if not data.exists() and not op.exists():return None
    return Controller(op,data,path.parent.parent/'logs'/(spec['name']+'.jsonl'))
class Controller:
    def __init__(self,op,data,log):
        self.code=runpy.run_path(str(op))['edit']
        self.handles=[];self.log=log
        self.meta=dict(program=sha(op),state=sha(data),interface=sha(Path(__file__)))
        with np.load(data,allow_pickle=False) as z:
            self.z={k:torch.from_numpy(z[k].copy()) for k in z.files}
    def close(self):
        for h in self.handles:h.remove()
        self.handles=[]
    def begin(self,model,pos,step):
        self.close()
        self.step=int(step)
        self.pos=pos.to(dtype=torch.long).reshape(-1)
        assert len(self.pos)==32256 and len(model.blocks)==50
        if 2<=self.step<=12:
            for layer in (12,24,36):
                self.handles.append(model.blocks[layer].attn.register_forward_hook(self.hook(layer)))
    def hook(self,layer):
        def apply(module,inputs,out):
            if not isinstance(out,torch.Tensor) or out.ndim!=2:
                raise ValueError('Expected unsharded rank-2 attention output')
            for k,v in self.z.items():self.z[k]=v.to(device=out.device)
            pos=self.pos.to(out.device)
            r,y,sim=self.code(out,pos,self.z,self.step,layer)
            assert torch.equal(r,pos[self.z['rows']]) and torch.isfinite(y).all()
            old=out.index_select(0,r).float()
            scale=(y.float()-old).square().mean(1).sqrt()
            rel=(y.float()-old).norm(dim=1)/old.norm(dim=1).clamp_min(1e-6)
            assert rel.max()<1.
            stat=dict(event='attention',**self.meta,step=self.step,layer=layer,shape=list(out.shape),
                      changed=int((scale>0).sum()),rms=float(scale.square().mean().sqrt()),
                      maximum_relative=float(rel.max()),mean_similarity=float(sim),
                      parts=[float(scale[self.z['part']==i].mean()) for i in range(4)])
            if '_extra' in self.z:
                change=self.z['_extra']
                ids=self.z['contact'][:,0].unique()
                assert int((change>0).sum())==int((change[ids]>0).sum())
                stat.update(contact_rows=int((change>0).sum()),contact_peak=float(change.max()),
                            by_cell={str(int(self.z['rows'][i])):float(change[i]) for i in ids},
                            by_stamp={str(i):int(((change>0)&(self.z['stamp']==i)).sum()) for i in (41,44)})
            with self.log.open('a') as fp:print(json.dumps(stat),file=fp)
            out.index_copy_(0,r,y)
            return out
        return apply
