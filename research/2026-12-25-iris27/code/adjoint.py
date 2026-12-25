"""Visibility-weighted RGB adjoint for a locked, sorted Gaussian field."""
import triton
import triton.language as tl
from scene import *
from render import render
import learn
@triton.jit
def back(uv,con,op,ids,start,count,h,w,nx,residual,grad):
 tile=tl.program_id(0)
 lane=tl.arange(0,256)
 x=tile%nx*16+lane%16
 y=tile//nx*16+lane//16
 valid=(x<w)&(y<h)
 tr=valid.to(tl.float32)
 i=0
 begin=tl.load(start+tile)
 size=tl.load(count+tile)
 pix=(y*w+x)*4
 a=tl.load(residual+pix,mask=valid,other=0.)
 b=tl.load(residual+pix+1,mask=valid,other=0.)
 c=tl.load(residual+pix+2,mask=valid,other=0.)
 d=tl.load(residual+pix+3,mask=valid,other=0.)
 while (i<size)&(tl.max(tr,axis=0)>1.e-4):
  p=tl.load(ids+begin+i)
  dx=x+.5-tl.load(uv+p*2)
  dy=y+.5-tl.load(uv+p*2+1)
  v=-.5*(tl.load(con+p*3)*dx*dx+tl.load(con+p*3+2)*dy*dy)-tl.load(con+p*3+1)*dx*dy
  alf=tl.where((v<=0)&(tr>1.e-4),tl.minimum(.99,tl.load(op+p)*tl.exp(tl.minimum(v,0.))),0.)
  k=tr*alf
  tl.atomic_add(grad+4*p,tl.sum(k*a,axis=0))
  tl.atomic_add(grad+4*p+1,tl.sum(k*b,axis=0))
  tl.atomic_add(grad+4*p+2,tl.sum(k*c,axis=0))
  tl.atomic_add(grad+4*p+3,tl.sum(k*d,axis=0))
  tr=tr*(1-alf)
  i+=1
def gradient(sync,res):
 out=t.zeros((len(sync[0]),4),device='cuda')
 back[(len(sync[4]),)](*sync,res.contiguous(),out,num_warps=4)
 return out
def verify():
 t.manual_seed(811)
 n=69;s=[]
 col=t.rand(n,4,device='cuda');res=t.randn(57,61,4,device='cuda')
 im,_=raster(t.rand(n,2,device='cuda')*56,t.rand(n,device='cuda')+.1,T([[.25,-.08,.25]]).expand(n,3).contiguous(),t.rand(n,device='cuda'),col,T([10.]*n),57,61,s)
 left=float((im*res).sum());right=float((gradient(s,res)*col).sum())
 diff=abs(left-right)
 assert diff<.0004,diff
 return diff
def run(seed,rounds,tag):
 err=verify()
 s=Scan();start=time.time()
 learn.rows=json.load(open('data/corrected.json'))
 frames=list(learn.obs(s,'fit'))
 update=t.zeros_like(s.dc);history=[]
 for epoch in range(rounds):
  total=s.dc.new_zeros((len(s.xyz),4))
  order=np.random.default_rng(seed+epoch).permutation(len(frames))
  for index in order[:106]:
   fn,C,gt,(uv,z,con,r)=frames[index]
   m=(z>.15)&(uv[:,0]>-r)&(uv[:,0]<640+r)&(uv[:,1]>-r)&(uv[:,1]<480+r)&(r<960)
   ctx=[];incol=s.color(C)+update
   im,a=raster(*[x[m].contiguous() for x in [uv,z,con,s.op,incol.clamp(0,1),r]],480,640,ctx)
   mask=(gt.amax(2)>.04)&(a>.87)
   residual=t.cat([(gt-im).clamp(-.15,.15)*mask[:,:,None],mask.float()[:,:,None]],2)
   total[m]+=gradient(ctx,residual)
  step=total[:,:3]/(2+total[:,3:4])
  update=(update*.94+step*.97).clamp(-.105,.105)
  update[s.plate]=0
  history.append([float(update.abs().mean()),int((total[:,3]>1).sum())])
  print('epoch',epoch,history[-1],flush=True)
 results={}
 for g in ['dev','check']:
  results[g]=learn.eval_group(s,g,dict(sh=s.color,delta=lambda C:s.color(C)+update))
  print(g,[learn.summary(results[g],k)for k in ['sh','delta']])
 results.update(seed=seed,elapsed=time.time()-start,adjoint_error=err,history=history)
 Path('work',tag+'.json').write_text(json.dumps(results,indent=1))
 np.save('work/'+tag+'.npy',update.cpu().numpy())
 if tag=='delta':render(s,'residual',lambda C:s.color(C)+update)
if __name__=='__main__':run(int(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
