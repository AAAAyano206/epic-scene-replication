import torch,runpy,os,numpy as np,tempfile,json,pathlib
os.environ['GUIDE_DEVICE']='1'
base=runpy.run_path('worker/constraint.py')
apply=runpy.run_path('worker/material.py')['apply']
torch.manual_seed(9652259)
x=torch.randn(32256,96,device='cuda',dtype=torch.bfloat16)
ref=torch.randn_like(x)
maps=[torch.rand(32256,1,device='cuda') for _ in range(3)]
with tempfile.TemporaryDirectory() as d:
 log=pathlib.Path(d)/'test'
 with np.load('clips/coupled.material.npz') as m:
  z={k:torch.from_numpy(m[k]) for k in m.files}
 spec={'anchor':.96,'guide':True,'apply':apply,'material':z}
 fn=base['constrain']
 base['capture'].__wrapped__.__globals__['control']=ref,maps,32,24,42,log,spec
 for i in range(14):
  u=1-i/14;s=3.8*u/(1+2.8*u)
  v=torch.randn_like(x)
  fn(x,v,s,i,14)
  assert torch.isfinite(v).all()
 data=[json.loads(l) for l in log.read_text().splitlines()]
 assert len(data)==24 and base['capture'].__wrapped__.__globals__['control'] is None
 print(json.dumps(dict(dtype='bfloat16',synthetic=True,guide_steps=14,coupled_updates=10,release=True)))
