"""Compare two runs. Check contact proxies, intervals, rope endpoints and pressure."""
from pathlib import Path
import numpy as np,json,hashlib
D=Path(__file__).resolve().parent
meta=json.loads((D/'report.json').read_text())
def read(name,record):
 f=D/name
 assert hashlib.sha256(f.read_bytes()).hexdigest()==record['cache_sha256']
 return dict(np.load(f))
a=read('world.npz',meta);b=read('world-no-crush.npz',meta['no_crush_control'])
ev=meta['events'];c,l,s,h,u,t,r=[ev[k]for k in ('vault_police_contact','police_lift','police_side','roof_contact','police_inverted','police_stopped','release')]
assert c<l<s<h<u<t<r
p=a['pos'];rot=a['rot'];k=a['ledger']
assert np.allclose(p[:h],b['pos'][:h]) and np.max(b['crush'])==0.
assert np.all(a['tension'][r:]==0.) and np.all(a['tension'][r-1]>0)
assert np.allclose(a['hooks'][:r],a['rope_points'][:r,:,[0,-1]])
assert np.all(np.diff(a['crush'],axis=0)>=0.)
assert np.max(np.abs(p[t+4:,3]-p[-1,3]))<.01
# A finite, rotated cross-section. For each longitudinal police station,
# project all the support nodes back into vault-local x/y. A negative gap
# means local spring compression. This is a proxy, not a triangle test.
clear=[]
for i in range(t):
 depth=a['crush'][i]
 side=[(-.84,-.76),(.84,-.76),(-.96,-.38),(.96,-.38),(-.97,.18),(.97,.18),
       (-.62,.712-depth[0]),(.62,.712-depth[1]),(-.285,.759-depth[0]),(.285,.759-depth[1])]
 q=np.array([(x,y,z)for x,z in side for y in np.linspace(-2.42,2.42,61)])
 delta=(q @ rot[i,3].T+p[i,3]-p[i,2]) @ rot[i,2]
 clear.append(np.min(np.max(np.abs(delta)-[1.70,1.70,1.55],axis=1)))
diff=a['rope_points'][:r]-p[:r,3,None,None]
local=np.einsum('tijk,tkl->tijl',diff,rot[:r,3])
distance=(abs(local)-np.array([.97,2.48,.76])).clip(min=0)
rope_gap=float(np.min(np.linalg.norm(distance,axis=-1)))
assert rope_gap>.022
def profile(w):
 q=w['pos'][:,3]
 return dict(rest_m=q[-1].tolist(),final_angle_deg=float(np.rad2deg(w['ledger'][-1,2])),
             max_roll_deg_s=float(np.rad2deg(abs(w['ledger'][:,3]).max())),slide_from_first_roof_contact_m=float(np.linalg.norm(np.diff(q[h:,:2],axis=0),axis=1).sum()))
report=dict(with_crush=profile(a),rigid_roof=profile(b),initial_state_equal=True,
            final_horizontal_separation_m=float(np.linalg.norm(p[-1,3,:2]-b['pos'][-1,3,:2])),
            vault_lateral_travel_to_contact_m=float(p[c,2,0]-p[0,2,0]),vault_vx_mps_at_contact_and_0p25s_later=np.gradient(p[:,2,0]*120)[[c,c+30]].tolist(),
            vault_police_max_proxy_compression_m=float(max(0.,-min(clear))),nearest_attached_rope_point_to_police_box_m=rope_gap,
            island_impulse_frames=np.where(k[:,1]>0)[0].tolist(),first_level_inverted=int(np.where(k[:,2]>np.pi)[0][0]),
            roof_force_peak_frame=int(np.argmax(a['roof_reaction'].max(axis=1))))
(D/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
