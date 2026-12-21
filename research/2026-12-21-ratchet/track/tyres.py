"""Audit visible right-wheel geometry against the finite median, before any video model."""
from pathlib import Path
import json,numpy as np
D=Path(__file__).resolve().parent
R=D.parents[2]/'.runtime/rivet'
T=np.load(D/'control.npz')
W=np.load(R/'path.npz')
M=np.load(R/'taurus/all.npz')['mesh']
s=M[(M[:,6]>0)&(M[:,0]>0)]
# Deduplicate triangle corners. Match the tyre aspect fix and wheel rotation in the shader.
s=np.unique(s[:,[0,1,2,8,9,10,11]],axis=0)
s[:,1]=s[:,5]+(s[:,1]-s[:,5])*1.067/.986
pos=W['pos'][32165:32645,3]
rot=W['rot'][32165:32645,3]
spin=W['spin'][32165:32645,3]
def ease(a,b,x):
 t=np.clip((x-a)/(b-a),0,1)
 return t*t*(3-2*t)
log=[]
req=np.zeros((480,3));clouds=[]
for i in range(120):
 p=s[:,:3].copy()
 c=np.cos(spin[i]);v=np.sin(spin[i])
 p[:,1:]=(p[:,1:]-s[:,5:7])@np.array([[c,-v],[v,c]])+s[:,5:7]
 world=p@rot[i].T+pos[i]
 z=world[:,2]
 patch=ease(.002,.055,z)*(1-ease(.095,.15,z))
 z-=np.minimum(np.maximum(z,0),.017*patch)
 z+=.5*(np.sqrt((z-.001)**2+.000036)-(z-.001))
 # The median consists of separate body and top boxes. Positive = inside all six faces.
 clearance=np.full(len(p),-100.)
 clouds.append(world)
 for j,lo in enumerate((6.,9.2,12.4)):
  hi=min(13.5,lo+3.2)
  roi=world[(world[:,1]>=lo)&(world[:,1]<=hi)&(world[:,2]<=.283)]
  if len(roi):req[i,j]=max(0.,roi[:,0].max()-5.617+.002)
  for hw,short,bottom,top in [(.183,.004,0,.28),(.186,.0045,.2335,.2805)]:
   distances=np.minimum(world-[5.803-hw,lo+short,bottom],[5.803+hw,hi-short,top]-world)
   clearance=np.maximum(clearance,np.min(distances,axis=1))
 depth=[clearance[s[:,1]*sign>0].max() for sign in (1,-1)]
 log.append([i,*depth])
a=np.array(log)
np.savetxt(D/'tyres.csv',a,fmt=['%d','%.7f','%.7f'],delimiter=',',header='frame,right_front_max_inside_m,right_rear_max_inside_m',comments='')
report={'units':'metres','range':[0,119],'source':'Taurus fitted wheel groups, rigid body motion, spin, footprint and finite median boxes. Vertex test only. Not an impulse or a measurement of generated pixels.'}
for j,label in enumerate(('right_front','right_rear'),1):
 rows=np.flatnonzero(a[:,j]>0)
 report[label]={'frames_inside':rows.tolist(),'max_inside_m':float(max(0,a[:,j].max())),'peak_frame':int(np.argmax(a[:,j])) if len(rows) else None}
print(report)
(D/'tyres.json').write_text(json.dumps(report,indent=2)+'\n')
# Alternative modular barrier. Fixed trajectory for the car; satisfy unilateral contact
# by sliding individual curb sections. Tangential friction acts during and after slip.
dx=np.zeros_like(req);speed=np.zeros_like(req)
for i in range(1,len(dx)):
 speed[i]=np.maximum(speed[i-1]-.82*9.81/120,0.)
 free=dx[i-1]+speed[i]/120
 dx[i]=np.maximum(free,req[i])
 speed[i]=np.maximum(speed[i],np.minimum(1.45,(dx[i]-dx[i-1])*120))
corrected=[]
for i,w in enumerate(clouds):
 val=-999.
 for j,lo in enumerate((6.,9.2,12.4)):
  hi=min(13.5,lo+3.2)
  for hw,short,bottom,top in [(.183,.004,0,.28),(.186,.0045,.2335,.2805)]:
   ds=np.minimum(w-[5.803+dx[i,j]-hw,lo+short,bottom],[5.803+dx[i,j]+hw,hi-short,top]-w)
   val=max(val,np.min(ds,axis=1).max())
 corrected.append(max(val,0))
dest=D.parent/'curb'
np.savetxt(dest/'slip.csv',dx,delimiter=',',fmt='%.8f',header='section_a_m,section_b_m,section_c_m',comments='')
new=dict(max_remaining_vertex_intrusion_m=float(max(corrected)),end_translation_m=dx[-1].tolist(),max_frame_step_m=float(np.diff(dx,axis=0).max()),first_motion_frames=[int(q[0]) if len(q) else None for q in (np.flatnonzero(c) for c in dx.T)])
(dest/'check.json').write_text(json.dumps(new,indent=2)+'\n')
print(new)
