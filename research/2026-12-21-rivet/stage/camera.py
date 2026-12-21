"""Lens and support rig. Camera changes never reset an actor or move a hook."""
from route import *
def impact(w):
 from shoot import rail
 z=dict(np.load(Q/'world.npz'))
 a,b,c=rail(z,json.loads((Q/'report.json').read_text())['events'])
 a,b,c=a[:690].copy(),b[:690].copy(),c[:690].copy()
 # Causal damped mount displacement. Impulses use body velocity discontinuities and roof load.
 vel=np.gradient(z['pos'][:,3],axis=0)*HZ
 dv=np.linalg.norm(np.diff(vel,axis=0,prepend=vel[:1]),axis=1)[:690]
 f=dv+.39*np.sum(z['roof_reaction'][:690],1)/16500.
 t=np.arange(108)/120
 kernel=np.exp(-10*t)*np.sin(36*t)
 q=np.convolve(f,kernel)[:690];q/=(abs(q).max()+1e-8)
 j=np.column_stack([q,np.roll(q,2),np.roll(q,4)])
 a+=j*[.058,.019,.039];b+=j*[-.027,.005,.037]
 # A modest early push-in leaves the island and both tow vehicles legible.
 c+=.94*np.sin(np.pi*np.arange(690)/689)**2
 return a,b,c
# Name, reference subject, camera start and end, lens start/end, aim offset in road axes.
rigs={
 'crane':(2,(9,-30,36),(-9,-22,24),32,26,(0,6,0)),
 'mast':(2,(-11,19,18),(11,23,27),26,34,(0,4,0)),
 'pair':(1,(0,19,1.4),(-2,13,1),39,33,(-2.6,0,1)),
 'left':(0,(-5,8,.7),(-5,3,1.2),36,31,(0,.7,.86)),
 'door':(1,(5,-.3,1.15),(4,3,.83),30,29,(0,.4,.95)),
 'rim':(0,(-2.6,2.2,.42),(-2.05,1.46,.54),43,35,(-.93,1.78,.51)),
 'winch':(0,(-1,-5,1.25),(.46,-5.8,.56),33,43,(0,-2.6,.52)),
 'cable':(2,(-4,4,.53),(-3,6,.68),23,24,(.1,2,.74)),
 'cross':(2,(7,-6,2.54),(9,5,1.15),28,33,(0,1,1.2)),
 'slide':(2,(-5.6,-8,.61),(-4,-9,1.26),34,33,(0,-.5,1.1)),
 'safe':(2,(.7,-8,.54),(-.7,-8,1.5),38,40,(0,-1.7,1.25)),
 'pursuit':(3,(-1,-11,3),(3,-10,.95),34,36,(0,3,.85)),
 'siren':(3,(4,6,1.4),(3,4,1.57),45,39,(0,0,1.35)),
 'hood':(3,(-.35,1.6,1.66),(-.44,1.55,1.71),32,40,(-1.2,20,1.5)),
 'orbit':(2,(-9,-8,5),(-8,6,2),28,24,(0,3,1.25)),
 'tail':(1,(3,-8,1),(4,-7,2.1),38,35,(-.7,-1,.97)),
 'line':(2,(-1,-24,10),(5,-25,8),38,43,(0,6,1.45)),
 'flyby':(0,(-11,0,.7),(-11,0,.7),30,25,(0,0,1)),
 'flyright':(1,(10,0,1.25),(10,0,1.25),35,29,(0,0,1)),
 'chase':(2,(9,-18,5.2),(7,-16,2.1),34,32,(0,5,1.46)),
 'high':(2,(2,6,44),(-8,3,37),39,34,(0,5,0)),
 'release':(2,(-7,6.5,22),(4,7,28),24,24,(0,7,.4)),
 'away':(2,(-9,-14,6),(-3,-23,13),36,35,(0,12,.3)),
 'end':(1,(5,-18,5.2),(9,-60,22),29,39,(-3,0,0)),
}
groups=[
 (0,24,'crane safe winch left cable pair rim line'),
 (24,60,'flyby pair door mast tail cross left safe flyright crane cable orbit'),
 (60,105,'pursuit hood line siren flyby left pair high door pursuit slide hood orbit rim cross'),
 (105,150,'mast tail rim left cross crane flyright line slide cable flyby high pair winch tail'),
 (150,200,'chase siren mast door flyby hood slide rim line left flyright pursuit winch crane safe pair'),
 (200,236,'siren line hood orbit winch door cross pursuit flyright pair high cable'),
 (236,HIT/120,'mast pursuit slide siren left chase flyby tail hood safe high'),
 ((HIT+690)/120,276.5,'line'),
 (276.5,280,'release'),
 (280,285,'away'),
 (285,300,'rim pair flyright end')]
def schedule():
 out=[]
 for g,(a,b,order)in enumerate(groups):
  shots=order.split()
  weights=np.array([1.5 if s in ('crane','mast','line','high','away','end')else (.62 if s in ('rim','flyby','flyright','winch')else 1.)for s in shots])
  f=5*np.rint(24*(a+(b-a)*np.r_[0,weights.cumsum()]/weights.sum())).astype(int)
  for h,name in enumerate(shots):out.append((int(f[h]),int(f[h+1]),name,g))
 out.append((HIT,HIT+690,'roll',7));out.sort()
 assert out[0][0]==0 and out[-1][1]==36000 and all(u[1]==v[0]for u,v in zip(out,out[1:]))
 return out
def film(w):
 pos=w['pos'];rot=w['rot'];eye=np.zeros((36000,3));look=eye.copy();lens=eye[:,0].copy()
 shots=schedule()
 for j,(a,b,name,g)in enumerate(shots):
  if name=='roll':
   eye[a:b],look[a:b],lens[a:b]=impact(w);continue
  k,start,end,l0,l1,goal=rigs[name]
  t=np.arange(a,b)/120.;u=np.linspace(0,1,b-a)
  p=pos[a:b,k].astype(float).copy();p[:,2]=0
  r=rot[a:b,k].astype(float)
  if k==2:
   ang=np.arctan((road(p[:,1]+.5)-road(p[:,1]-.5)));r=turn(ang)
  ratio=.7*u+.3*ramp(u)
  delta=np.array(start)+(np.array(end)-start)*ratio[:,None]
  if name in ['flyby','flyright']:
   m=(b-a)//2
   fixed=p[m]+r[m]@np.array(start)
   fixed[0]=road(fixed[1])+(-7.92 if name=='flyby' else 8.27)
   fixed[2]=1.16 if name=='flyby' else .78
   eye[a:b]=fixed
   # Controlled pan with a short lag toward the exit of the frame.
   look[a:b]=p+np.array(goal)
   look[a:b,1]=fixed[1]+(p[:,1]-fixed[1])*.57
  else:
   eye[a:b]=p+np.einsum('ijk,ik->ij',r,delta)
   look[a:b]=p+r @ np.array(goal)
  if name in ('mast','crane','high','line','chase','orbit'):
   x=road(eye[a:b,1]);eye[a:b,0]=x+np.clip(eye[a:b,0]-x,-8.7,10.8)
  if name in ('rim','door','left','tail','pair','hood','siren','winch'):
   look[a:b,2]+=pos[a:b,k,2]-pos[a,k,2]
  # Road rigs move by millimetres. Aerial cameras stay isolated.
  if start[2]<6 and 'fly' not in name:
   z=.005*np.sin(17.1*t)+.002*np.cos(t*39.8)
   eye[a:b,2]+=z;look[a:b,2]+=z*.32
  # Keep the moving side rig out of opposing traffic.
  if name in ('left','door','tail','siren','pursuit','cross','orbit','chase','slide'):
   x=road(eye[a:b,1]);eye[a:b,0]=x+np.clip(eye[a:b,0]-x,-8.44,8.44)
  # Guard the tracking rig against curbs. Do not clamp static, passing shots.
  if 'fly' not in name and start[2]<10:
   x=road(eye[a:b,1]);eye[a:b,0]=x+np.clip(eye[a:b,0]-x,-12.4,12.4)
  lens[a:b]=(l0+(l1-l0)*ratio)*(1.+.054*np.sin(j*4.723))
 w['camvel']=np.gradient(eye,axis=0)*120
 return eye,look,lens
if __name__=='__main__':
 w=dict(np.load(Q/'path.npz'));eye,aim,lens=film(w)
 shot=schedule()
 (D/'story/cuts.tsv').write_text('first24\tend24\trig\tact\n'+''.join(f'{a//5}\t{b//5}\t{k}\t{g}\n' for a,b,k,g in shot))
 np.savez_compressed(Q/'camera.npz',eye=eye,aim=aim,lens=lens,camvel=w['camvel'])
 np.savetxt(D/'evidence/camera.tsv',np.column_stack([np.arange(690),eye[HIT:HIT+690],aim[HIT:HIT+690],lens[HIT:HIT+690]]),fmt=['%d']+['%.6f']*7,delimiter='\t',header='frame\tx\ty\tz\ttarget_x\ttarget_y\ttarget_z\tlens_mm')
 print(len(shot),np.isfinite(eye).all())
