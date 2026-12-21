"""Measure every physical exposure, including quiet frames, on a separate GPU."""
import subprocess as sp,sys,json,hashlib
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
torch.set_num_threads(1)
def read(p):
 return sp.Popen(['ffmpeg','-nostdin','-v','error','-threads','2','-i',p,'-filter_threads','1','-vf','format=gray','-f','rawvideo','-threads','1','-'],stdout=sp.PIPE)
def block(stream,n):
 a=stream.stdout.read(1344*624*n)
 return torch.tensor(np.frombuffer(a,dtype='uint8').reshape(n,624,1344),device='cuda').float()
def measure(key):
 masks=np.load('neural/layers.npz')['layers']
 base=read('guide-120.mp4');film=read('neural/'+key+'.mp4')
 prev=None;out=[]
 kernel=torch.tensor([[[[-1,0,1],[-2,0,2],[-1,0,1]]]],device='cuda',dtype=torch.float32)
 kernel=torch.cat([kernel,kernel.transpose(-1,-2)])
 with torch.inference_mode():
  for start in range(0,690,10):
   a,b=block(base,10),block(film,10)
   x=torch.stack((a,b))
   edge=F.conv2d(x.flatten(0,1)[:,None],kernel,padding=1).square().sum(1).sqrt().view_as(x)
   mask=F.interpolate(torch.tensor(masks[start:start+10,:,:,0],device='cuda')[:,None].float(),scale_factor=3)[:,0]
   hit=(mask>0)&(edge[0]>110)
   match=F.max_pool2d(edge[1][:,None],5,1,2)[:,0]>75
   delta=b-a
   co=torch.cat([delta[:1] if prev is None else prev,delta])
   stable=(torch.cat([a[:1] if prev is None else old,a]).diff(dim=0)).abs()<3
   prev,old=delta[-1:],a[-1:]
   z=torch.stack([hit.sum((1,2)),(hit&match).sum((1,2)),delta.abs().mean((1,2)),(co.diff(dim=0).abs()*stable).sum((1,2))/stable.sum((1,2)).clamp_min(1)],dim=1)
   out+=z.cpu().tolist()
 assert base.wait()==film.wait()==0
 z=np.array(out)
 np.savetxt('neural/'+key+'-qa.tsv',z,fmt=['%d','%d','%.4f','%.4f'],delimiter='\t',header='source_edges\tnear_2px\tmean_abs_luma_error\tstable_area_change')
 print(key,len(z),round(z[:,1].sum()/z[:,0].sum(),5),np.round(z[:,2:].mean(0),4),flush=True)
for j in sys.argv[1:]:measure(j)
