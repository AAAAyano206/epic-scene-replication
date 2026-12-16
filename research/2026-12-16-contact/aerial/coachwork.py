"""Longitudinal sections of the two shells. Body axes are right, forward, up in metres.
Material coordinates are surveyed on the original H3 photograph in pixels.
"""
import numpy as np
# longitudinal, half width, section crown, edge, top and side material landmarks
black=[
 (2.34,.85,1.06,.84,98,442,647),(2.30,.98,1.20,1.02,106,440,651),
 (2.12,1.03,1.29,1.23,122,435,655),(1.75,1.03,1.31,1.27,157,420,665),
 (1.12,1.03,1.36,1.31,211,416,666),(.98,1.025,1.38,1.29,226,417,665),
 (.66,1.018,1.82,1.29,254,418,662),(.61,1.01,1.88,1.27,264,417,661),
 (.33,1.01,1.90,1.235,290,414,661),(-.89,1.024,1.90,1.225,432,402,659),
 (-1.13,1.025,1.905,1.235,460,399,663),(-1.80,1.03,1.88,1.25,550,390,664),
 (-1.96,1.03,1.83,1.24,566,390,662),(-2.07,1.028,1.29,1.16,582,391,656),
 (-2.16,1.00,.86,.82,611,397,654),(-2.20,.925,.50,.43,640,407,644)]
yellow=[
 (2.18,.74,.49,.33,118,736,862),(2.12,.855,.525,.42,133,710,879),
 (1.87,.93,.58,.56,166,689,902),(1.54,.95,.63,.68,192,683,913),
 (1.03,.95,.715,.685,237,685,914),(.85,.948,.84,.70,255,686,918),
 (.34,.938,1.09,.678,314,692,917),(.25,.936,1.115,.665,327,692,918),
 (-.47,.92,1.135,.68,429,693,929),(-.75,.932,1.123,.695,469,695,935),
 (-1.25,.95,1.013,.78,533,695,945),(-1.59,.95,.94,.765,576,698,944),
 (-1.90,.937,.885,.744,630,710,938),(-2.08,.925,.83,.73,655,717,936),
 (-2.12,.887,.685,.61,664,719,935)]
def mesh(k):
 rows=np.array([black,yellow][k],float)[::-1]
 y=np.sort(np.unique(np.r_[np.linspace(*rows[[0,-1],0],145),rows[:,0]]))
 ys=np.broadcast_to(y[:,None],(len(y),101))
 w,z,edge,v,l,r=[np.interp(y,rows[:,0],col)[:,None] for col in rows.T[1:]]
 u=np.broadcast_to(np.linspace(-1,1,101)[None,:],ys.shape)
 shell=np.abs(u)
 def smooth(a,b,x):
  t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)
 sides=smooth(.78 if k==0 else .565,.97 if k==0 else .855,shell)
 if k==0:
  # Project the sheet metal, glass and gutter separately, avoiding the offside reflection baked into the reference.
  uu=(u+1)*.5
  belt=smooth(.98,.64,ys)*smooth(-2.15,-1.95,ys)
  hand=uu*np.where(u>0,1-.13*belt,1-.012*belt)-belt*.004
  hand=hand+.096*belt*smooth(.87,1,u)
  hand=uu-.059*belt*np.cos(u*1.571)**2-.072*belt*smooth(.25,.74,u)*(1-smooth(.79,1,u))
 else:
  hand=(u+1)*.5
 x=l+(r-l)*hand
 if k==0:
  front=(ys>.99)
  # Reproject the stripes in the two paint domains, keep metal, windscreen, seals and gutters independent.
  hood=np.interp(u,[-1,-.72,-.285,-.043,.043,.285,.72,1],[0.,.152,.294,.464,.552,.714,.854,1.])
  roof=np.interp(u,[-1,-.78,-.284,-.043,.043,.284,.78,1],[0.,.107,.212,.39,.435,.615,.822,1.])
  # Line centres change with the photographic lens, roof is offset from the projected rocker.
  roof+=.075*np.clip((ys+1.8)/2.4,0,1)*np.maximum(0.,1.-np.abs(u)**3)
  x=np.where(front,l+(r-l)*hood,x)
  x=np.where((ys<.6)&(ys> -1.96),l+(r-l)*roof,x)
 zc=z*(1-sides)+edge*sides-.022*shell**2-.048*smooth(.93,1,shell)
 # Narrow rain gutters and front bonnet, mouldings kept below the roof ridge.
 if k==0:zc+=.018*np.exp(-((shell-.785)*71)**2)*belt
 else:zc+=.035*np.exp(-((shell-.87)*13)**2)*smooth(.6,1.2,ys)
 surface=np.stack([w*u,ys,zc,x,v+0*u,0*u],-1)
 parts=[surface]
 for edge in [surface[:,0],surface[:,-1],surface[0],surface[-1]]:
  down=edge.copy();down[:,2]=.22 if k==0 else .105;down[:,0]*=.97;down[:,5]=1
  rim=edge.copy();rim[:,2]-=.048;rim[:,5]=.84
  parts.append(np.stack([edge,rim,down]))
 # Flat contact returns on the two fender lips, with a lower rolled flange.
 if k==0:
  t,b=np.meshgrid(np.linspace(1.24,2.194,43),np.linspace(0,1,11))
  parts.append(np.stack([1.03-.026*(b**5+(1-b)**4),t,.54+.76*b,658+4*b,208.-(t-1.24)*72.,.23+.42*(1-b)],-1))
 else:
  t,b=np.meshgrid(np.linspace(-1.949,-.91,45),np.linspace(0,1,12))
  parts.append(np.stack([-.95+.023*(b**5+(1-b)**4),t,.36+.43*b,703-3*b,491.-(t+.91)*126.,.05+.56*(1-b)],-1))
 # Vertical rear spare housing on the SUV.
 if k==0:
  a,t=np.meshgrid(np.linspace(0,np.pi*2,57),np.linspace(-1,1,17))
  rr=.402*(1-.135*np.abs(t)**6)
  parts.append(np.stack([rr*np.cos(a),-2.235+.175*t,1.045+rr*np.sin(a),502+60*np.cos(a),633-23*t-4*np.sin(a),t*0+.08],-1))
  for s in [-1,1]:
   a,b=np.meshgrid(np.linspace(0,np.pi*2,57),np.linspace(0,1,13))
   parts.append(np.stack([.368*b*np.cos(a),-2.235+.175*s+.008*s*(1-b),1.045+.368*b*np.sin(a),504+55*b*np.cos(a),655-7*b*np.sin(a),a*0+.28],-1))
 if k==1:
  # Rear wing, stanchions and endplates are outside the deck volume.
  def surface(u,v,z,shading=0.):
   return np.stack([u,v,z,428+6*u,375+7*v,shading+0*u],-1)
  a,b=np.meshgrid(np.linspace(-1,1,37),np.linspace(-1,1,12))
  yy=-1.832-.13*a*a+.101*b
  zz=1.057+.016*(1-b*b)-.016*b+.015*a*a
  parts.append(surface(.851*a,yy,zz))
  parts.append(surface(.851*a,yy,zz-.038,.31))
  for s in [-1,1]:
   parts.append(surface(.847*s+.006*a,yy[:,0:1]+.018*a,.995+.074*a,.16))
   parts.append(surface(.421*s+.012*b,-1.83+.066*b+.021*a,.955+.1*a,.55))
   parts.append(surface(.851*a,-1.832-.13*a*a+.101*s+.0*b,1.038-.016*s+.015*a*a+.019*b,.36))
 # Folded-glass mirror shells and stems stand off the doors. Wheels are separate meshes.
 for s in [-1,1]:
  a,b=np.meshgrid(np.linspace(0,np.pi*2,33),np.linspace(-np.pi/2,np.pi/2,13))
  xx=np.cos(a)*np.cos(b);yy=np.sin(a)*np.cos(b)
  parts.append(np.stack([s*((1.012 if k==0 else .989)+.105*xx),(.50 if k==0 else .54)+.062*yy,(1.37 if k==0 else .84)+.055*np.sin(b),
      (394 if k==0 else 934)+9*xx,(267 if k==0 else 301)-4*yy,xx*0+.075],-1))
 pieces=[];tri=[];start=0
 for part in parts:
  n,m,_=part.shape;ids=np.arange(n*m).reshape(n,m)[:-1,:-1].ravel()+start
  tri.append((ids[:,None]+np.array([0,1,m,m,1,m+1])).ravel())
  pieces.append(part.reshape(-1,6));start+=n*m
 return np.vstack(pieces).astype('f'),np.hstack(tri).astype('i')
