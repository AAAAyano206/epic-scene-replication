"""Bidirectional dense optical flow on generated frames, no motion synthesis."""
from pathlib import Path
import sys,torch,torchvision,json,hashlib,subprocess as sp,numpy as np,time
from torchvision.models.optical_flow import raft_large,Raft_Large_Weights
weight=Path('flow.pth')
with weight.open('rb') as fp:sha=hashlib.file_digest(fp,'sha256').hexdigest()
assert sha=='ff5fadd56d26b40647388883af1547351ea17868b765c05b27231e72dd16a322'
torch.set_num_threads(2)
net=raft_large(weights=None)
net.load_state_dict(torch.load(weight,map_location='cpu',weights_only=True))
net=net.eval().cuda()
torch.set_grad_enabled(False)
for slug in sys.argv[1:]:
    s=time.monotonic()
    input_file=Path('test')/(slug+'.mp4')
    with input_file.open('rb') as fp:dig=hashlib.file_digest(fp,'sha256').hexdigest()
    proc=sp.Popen(['ffmpeg','-v','error','-threads','2','-i',str(input_file),'-vf','scale=896:416:flags=area','-pix_fmt','rgb24','-threads','1','-f','rawvideo','-'],stdout=sp.PIPE)
    fields=[];batch=[]
    def evaluate(batch):
        x=torch.from_numpy(np.stack(batch)).to(device='cuda',dtype=torch.float32).permute(0,3,1,2).contiguous()/127.5-1.
        a=torch.cat((x[:-1],x[1:]),0);b=torch.cat((x[1:],x[:-1]),0)
        # Recover original frame pixels. Keep a measurement grid every six original pixels.
        f=net(a,b,num_flow_updates=12)[-1][:,:,::4,::4].permute(0,2,3,1)*1.5
        fields.append(torch.stack(f.chunk(2),dim=1).cpu().numpy())
    for j in range(96):
        b=proc.stdout.read(896*416*3)
        assert len(b)==896*416*3
        batch.append(np.frombuffer(b,'u1').reshape(416,896,3))
        if len(batch)==4 or j==95:
            evaluate(batch);batch=batch[-1:]
    assert not proc.stdout.read(1) and proc.wait()==0
    f=np.concatenate(fields)
    assert f.shape==(95,2,104,224,2) and np.isfinite(f).all()
    np.savez_compressed('test/'+slug+'-flow.npz',grid=(np.clip(f*32,-32767,32767)).round().astype('<i2'))
    meta=dict(model='torchvision.raft_large',weights=Raft_Large_Weights.DEFAULT.url,weight_hash=sha,source_hash=dig,torch=torch.__version__,torchvision=torchvision.__version__,elapsed=round(time.monotonic()-s,3),device=torch.cuda.get_device_name(),shape=list(f.shape),peak_vram_mb=round(torch.cuda.max_memory_allocated()/1e6,1))
    Path('test/'+slug+'-flow.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(slug,meta['elapsed'],meta['peak_vram_mb'],flush=True)
