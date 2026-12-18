"""Transform the registered northern facade for an eastward sightline across the basin."""
from pathlib import Path
import math,numpy as np,sys
H=Path(__file__).resolve().parents[1];W=H.parents[1]/'.runtime/harbor'
sys.path.insert(0,str(H.parent/'2026-12-17-switchyard'))
from gaussian.district import _yaw_quaternions
q=np.memmap(W/'ground/field.bin',dtype='f',mode='r').reshape(-1,14)
a=q[q[:,1]>880].copy()
a[:,:3]=(a[:,:3]-[434.5,1128.,0])*[-1.,-1.,1.]+[936.,640.,.0]
a[:,6:10]=_yaw_quaternions(a[:,6:10],math.pi)
assert a[:,0].min()>935
d=W/'basin'
d.mkdir(exist_ok=True)
a.tofile(d/'field.bin')
print(len(a))
