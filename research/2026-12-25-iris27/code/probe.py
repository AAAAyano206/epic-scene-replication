import torch
from raster import raster,raster_reference
torch.manual_seed(327)
for c in [3,5,8,12]:
 n=37
 args=[torch.rand(n,2,device='cuda')*30,torch.rand(n,device='cuda')+.1,torch.tensor([[.5,.1,.33]],device='cuda').expand(n,3).contiguous(),torch.rand(n,device='cuda'),torch.rand(n,c,device='cuda'),torch.full((n,),9.,device='cuda'),27,31]
 a=raster(*args);b=raster_reference(*args)
 d=max(float((x-y).abs().max()) for x,y in zip(a,b));print(c,d);assert d<.0001
