"""Compare per-exposure high contrast material edges on a dedicated CUDA device."""
import json,sys,subprocess as sp,hashlib
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
torch.set_num_threads(1)
def decode(file,count=158):
 args=['ffmpeg','-v','error','-nostdin','-threads','2','-i',file,'-filter_threads','1','-vf','crop=1344:624:0:(ih-624)/2,format=gray','-threads','1','-f','rawvideo','-']
 a=np.frombuffer(sp.check_output(args),dtype=np.uint8).reshape(-1,624,1344)
 assert len(a)==count,a.shape
 return a
def compare(j):
 idx=int(j[-1]);src='pass'+str(idx)
 a=decode(Path('clips')/(src+'.mp4'))
 b=decode(Path('takes')/(j+'.mp4'))
 raw=np.load(Path('clips')/(src+'.npz'))['condition'][:,24:232]
 rows=[]
 # Direction-independent gradient-neighbourhood correspondence. The test does
 # not prove the identity of individual fragments or the dynamics of panels.
 kernel=torch.tensor([[[[-1,0,1],[-2,0,2],[-1,0,1]]]],device='cuda',dtype=torch.float32)
 kernel=torch.cat([kernel,kernel.transpose(-1,-2)])
 for start in range(0,len(a),8):
  x=torch.tensor(np.stack((a[start:start+8],b[start:start+8])),device='cuda').float()
  edges=F.conv2d(x.flatten(0,1)[:,None],kernel,padding=1).square().sum(1).sqrt().view_as(x)
  guide=F.interpolate(torch.tensor(raw[start:start+8],device='cuda')[:,None].float(),scale_factor=3,mode='bilinear')[:,0]
  ok=(edges[0]>104)&(guide>80)
  ok[:,0:7]=False;ok[:,-7:]=False;ok[:,:,:7]=False;ok[:,:,-7:]=False
  match=F.max_pool2d(edges[1][:,None],7,1,3)[:,0]>68
  parts=torch.stack((ok.sum((1,2)),(match&ok).sum((1,2)),(x[0]-x[1]).abs().mean((1,2)),(x[0]-x[1]).mean((1,2))),1).cpu().numpy()
  rows+=parts.tolist()
 scores=np.array(rows)
 assert np.min(scores[:,0])>0
 result=dict(job=j,device=torch.cuda.get_device_name(),frames=len(a),sample_count=int(scores[:,0].sum()),hit_rate=float(scores[:,1].sum()/scores[:,0].sum()),worst=int(np.argmin(scores[:,1]/scores[:,0])),worst_rate=float(np.min(scores[:,1]/scores[:,0])),mean_abs_luma_error=float(scores[:,2].mean()))
 Path('logs/'+j+'-test.json').write_text(json.dumps(result,indent=1)+'\n')
 np.savetxt('logs/'+j+'-test.tsv',scores,fmt=['%d','%d','%.4f','%.4f'],delimiter='\t',header='source_edges\tnear_3px\tmean_abs_luma_error\tmean_signed_luma_error')
 print(result,flush=True)
if __name__=='__main__':
 for j in sys.argv[1:]:compare(j)
