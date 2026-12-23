"""Confirm the selected solution and repeat with an identical noncontact curb."""
from pathlib import Path
import json, numpy as np,hook
D=Path(__file__).resolve().parents[1]
params=[6.5,5.96,.32,-.55,.46,.6,8700,1.]
a=hook.sample(params,D)
b=hook.sample([6.5,30,.32,-.55,.46,.6,8700,1.],D/'control')
print('active',a,'without',b)
s=np.genfromtxt(D/'evidence/states.csv',delimiter=',',names=True).view(np.recarray)
assert not b['roof'] and not b['trip'] and a['pulse']==0 and a['tilt']<2
assert abs(a['roof'][0]-39.4)<1 and 175<a['roll'][-1]<190 and 4<a['speed'][-1]<6
assert np.ptp(s.door[84:])<1e-8 and np.all(np.diff(s.by[200:]-s.y[200:])>0)
assert np.all(s.force0[s.len0<=9.2]==0) and np.all(s.force1[s.len1<=9.2]==0)
z=np.genfromtxt(D/'evidence/yield.csv',delimiter=',',skip_header=1)
assert not np.any((z[:,1:6]==0)&(z[:,6:]>0))
(D/'evidence/chosen.json').write_text(json.dumps(dict(active=a,without_kerb=b,slide_m=float(s.y[475]-s.y[240]),last_door_change_step=int(max(z[z[:,6]>0,0]))),indent=2)+'\n')
