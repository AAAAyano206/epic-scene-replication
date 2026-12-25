"""Supervise a new appearance head from projections. Never update the GSA checkpoint."""
from render import *
from field27 import fit_view
corrected='corrected' in sys.argv
rows=json.load(open('data/corrected.json' if corrected else 'data/cameras.json'))
def obs(s,group):
 for row in rows:
  if row['group']!=group:continue
  R,C,K=T(row['R']),T(row['C']),row['K']
  gt=T(np.asarray(Image.open('data/photos/'+row['file']).convert('RGB')).copy())/255
  P=s.project(C,R,K);uv,z,con,r=P
  yield row['file'],C,gt,P
def learn(s,seed,steps):
 rgb=[];pos=[];vis=[]
 for fn,C,gt,P in obs(s,'fit'):
  uv,z,con,r=P
  h,w=gt.shape[:2]
  idx=uv.long();u,v=idx.T
  pix=(v*w+u).clamp(0,h*w-1)
  valid=(uv[:,0]>1)&(uv[:,1]>1)&(u<w-1)&(v<h-1)&(z>.15)&(s.op>.022)&(~s.plate)
  mins=z.new_full((h*w,),100.)
  mins.scatter_reduce_(0,pix[valid],z[valid],'amin')
  matched=gt.view(-1,3)[pix]
  use=valid&(z<mins[pix]+.052)&(matched.amax(1)>.035)
  rgb.append(matched);pos.append(C);vis.append(use)
 vis=t.stack(vis)
 pred,stats=fit_view(s.xyz,s.normal,s.parts,t.stack(rgb),t.stack(pos),vis,dict(seed=seed,steps=steps))
 conf=(vis.sum(0).float()/4).clamp(0,1)[:,None]
 def neural(C):return t.lerp(s.color(C),pred(C),conf).clamp(0,1)
 return neural,stats
@t.no_grad()
def eval_group(s,group,models):
 out=[]
 for fn,C,gt,P in obs(s,group):
  channels=t.cat([v(C).clamp(0,1) for v in models.values()],1)
  im,alpha=s.draw(P,channels,480,640)
  parts,_=s.draw(P,F.one_hot(s.parts,num_classes=6).float(),480,640)
  mask=(gt.amax(2)>.04)&(alpha>.87)&(parts[:,:,5]<.03)
  err=(im.view(480,640,-1,3)-gt[:,:,None,:]).abs().mean(3)
  part=parts.argmax(2)
  data=dict(file=fn,pixels=int(mask.sum()))
  for j,name in enumerate(models):
   data[name]=[round(float(err[:,:,j][m].mean())*255,4) if m.any() else None for m in [mask]+[mask&(part==i)for i in range(5)]]
  out.append(data)
 return out
def summary(rows,model,j=0):
 return np.mean([r[model][j] for r in rows if r[model][j]!=None])
def run(seed,steps):
 start=time.time();s=Scan()
 h=Path('work',('aligned' if corrected else '')+str(seed));h.mkdir(exist_ok=True)
 stats={}
 if seed==0:
  for g in ['dev','check']:
   out=eval_group(s,g,{'r27':lambda C:s.color(C,False),'r28':s.color})
   stats[g]=out
   print(g,summary(out,'r27'),summary(out,'r28'))
 else:
  net,stats=learn(s,seed,steps)
  print('fit',time.time()-start,stats['loss_start'],stats['loss_end'],flush=True)
  m={'r28':s.color,'r29':net}
  dev=eval_group(s,'dev',m)
  prior=[float(summary(dev,'r29',i)<summary(dev,'r28',i))*.45 for i in range(1,6)]+[0.]
  def fuse(C):return t.lerp(s.color(C),net(C),T(prior)[s.parts,None])
  stats.update(dev=dev,weights=prior,check=eval_group(s,'check',dict(**m,r30=fuse)))
  print('weights',prior,'check',[summary(stats['check'],k) for k in ['r28','r29','r30']])
  if seed==277:render(s,'retrained' if corrected else 'r29',net)
  render(s,('refit' if corrected else 'mix')+str(seed),fuse)
  for label,angles in [('fixed',YAW),('spare',[-43,-136,23,68,113,161])]:
   for i,a in enumerate(angles):
    C=camera(a,1440,810)[0]
    np.save(h/(label+str(i)+'.npy'),fuse(C).half().cpu().numpy())
 stats['seconds']=time.time()-start;stats['seed']=seed
 (h/'metrics.json').write_text(json.dumps(stats,indent=1,allow_nan=False))
if __name__=='__main__':run(int(sys.argv[1]),int(sys.argv[2]))
