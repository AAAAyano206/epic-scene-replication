"""Check contact eligibility and the two technical exports, without modifying gates."""
import csv,json,hashlib,numpy as np,cv2 as cv
from projection import a,p,D,E,O,F,gap
cv.setNumThreads(1)
changes=np.genfromtxt(E/'yield.csv',delimiter=',',skip_header=1)
assert np.all(changes[:,6:]>=0) and not np.any((changes[:,1:6]==0)&(changes[:,6:]>0))
assert np.all(np.diff(a.door)>=0) and np.ptp(a.door[84:])<1e-8
assert all(np.all(np.diff(a['p'+str(i)])>=0) for i in range(4))
assert np.all(a.vy>0) and np.all(np.diff(gap[200:])>0)
assert np.max(np.abs(p.force-np.stack([a['n'+str(i)] for i in range(4)],axis=1)))<1e-6
assert np.all(a.force0[a.len0<=8.48]==0) and np.all(a.force1[a.len1<=8.48]==0)
def digest(f):
    with open(f,'rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def frames(name,rate):
    cap=cv.VideoCapture(str(O/name))
    assert cap.get(7)==480 and cap.get(5)==rate
    h=hashlib.sha256()
    for i in range(480):
        ok,img=cap.read();assert ok
        h.update(img)
    cap.release();return h.hexdigest()
h=frames('witness.mp4',120)
assert h==frames('witness-slow.mp4',30)
result=dict(witness_decoded=h,source=digest(F/'outputs/fold.mp4'),n_intervals=len(a),
   no_plastic_growth_after_tick_84=True,max_door_mm=float(1000*a.door.max()),
   final_rail_mm=[float(1000*a['p'+str(i)][-1]) for i in range(4)],
   late_slip_m=float(a.y[475]-a.y[240]),gap_m=[float(a.by[i]-a.y[i]) for i in [200,475]],
   energy_J=float(a.work[-1]),peak_roof_N=float(p.force.sum(1).max()),
   door_last_step=int(max(changes[changes[:,6]>0,0])),
   first_roof_force_tick=int(np.flatnonzero(p.force.sum(1)>500)[0]),
   first_roof_set_tick=int(np.flatnonzero(a.p0+a.p1+a.p2+a.p3>0)[0]))
(E/'check.json').write_text(json.dumps(result,indent=1)+'\n')
print(result)
