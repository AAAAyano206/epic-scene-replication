from camera import *
from blocks import traffic
def run():
 w=dict(np.load(Q/'path.npz'));w.update(dict(np.load(Q/'camera.npz')))
 pos=w['pos'];rot=w['rot']
 rel=w['eye'][:,None]-pos
 proj=np.einsum('tni,tnij->tnj',rel,rot)
 extent=np.load(Q/'world.npz')['dimensions']*.5
 gap=np.max(np.abs(proj)-extent,2).min(1)
 print('camera at risk',[(a//5,k)for a,b,k,g in schedule()if gap[a:b].min()<.07])
 print('max lateral',np.max(np.abs(pos[:HIT,:,0]-road(pos[:HIT,:,1])),axis=0))
 near=[];edge=[]
 for i in range(0,36000,5):
  for k,x,r,v in traffic(w,i):
   dim=[1.23,2.98,2.56] if k==0 else [1.08,2.59,1.65]
   d=(pos[i]-x)@r
   if (np.max(abs(d[:,:2])-extent[:,:2]-dim[:2],axis=1)<0).any():near.append((i//5,k,np.argmin(np.linalg.norm(d,axis=1))))
   if np.max(abs((w['eye'][i]-x)@r)-dim)<0:edge.append((i//5,k))
 print('extra overlap candidates',len(near),near[:3],near[-3:],'camera',len(edge),edge[:10])
 z={'traffic_overlap_candidates':np.asarray(near,dtype=int).tolist(),'camera_traffic':edge,'camera_actors_min_m':float(gap.min()),'timeline':len(pos),'shot_count':len(schedule())}
 (D/'evidence/clearance.json').write_text(json.dumps(z,indent=1)+'\n')
if __name__=='__main__':run()
