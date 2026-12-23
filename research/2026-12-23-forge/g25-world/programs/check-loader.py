"""Verify inputs through the same SGLang loader, without loading model weights."""
import hashlib, json, numpy as np, torch
from pathlib import Path
from sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.cosmos3_simulation.transfer import load_control_frames,direct_resize_control
torch.set_num_threads(2)
def read(name):
    path=Path('inputs')/name
    t=load_control_frames(str(path),max_frames=129)
    assert tuple(t.shape)==(3,129,480,832)
    fitted=direct_resize_control(t,height=480,width=832,hint="depth")
    assert torch.equal(t.float(),fitted)
    x=t.numpy()
    return x,dict(control_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),tensor_sha256=hashlib.sha256(x.tobytes()).hexdigest(),shape=list(x.shape),fit_identity=True,fit_dtype=str(fitted.dtype))
out={}
for mode in ('legacy','lossless'):
    a,ap=read(mode+'-100.mp4')
    b,bp=read(mode+'-090.mp4')
    count=np.count_nonzero(a!=b,axis=(0,2,3))
    out[mode]=dict(base=ap,variant=bp,first=int(np.flatnonzero(count)[0]),values_different=count.tolist())
    print(mode,out[mode]['first'],flush=True)
    del a,b
Path('direct-loader.json').write_text(json.dumps(out,indent=1)+'\n')
