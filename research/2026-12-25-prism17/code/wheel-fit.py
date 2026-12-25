"""Estimate bounded per-material gains from a directional Cycles finite difference. Test on the other side."""
from pathlib import Path
import sys,json,cv2,numpy as np
D=Path(__file__).resolve().parents[1]
targets=[[(225,400,81),(855,403,85)],[(818,417,81),(173,407,86)]]
def image(f):
    a=cv2.imread(str(f));assert a is not None,f
    return a
def measure(a,pts):
    out=[]
    for x,y,r in pts:
        t=np.arange(-105,106)/100
        b=cv2.remap(a,(x+r*t[None,:]+t[:,None]*0).astype('f'),(y+r*t[:,None]+t[None,:]*0).astype('f'),cv2.INTER_LINEAR)
        rr=np.hypot(t[:,None],t[None,:])
        lum=cv2.cvtColor(b,cv2.COLOR_BGR2GRAY)
        neutral=np.ptp(b,axis=2)<38
        disc=np.median(lum[(rr>.29)&(rr<.55)&neutral])
        rubber=np.median(lum[(rr>.875)&(rr<.956)&neutral])
        metal=np.percentile(lum[(rr>.34)&(rr<.82)&neutral],96)
        out.append([disc,rubber,metal])
    return np.array(out)
def projected(i,path):
    m=json.loads((path/f'{i:02}.json').read_text())
    xyz=np.array([[1.17285,.9645,.340-m['drops_m'][0],1],[-1.44715,.924,.357-m['drops_m'][1],1]])
    if i==6:xyz[:,1]*=-1
    x,y,z,_=(xyz@np.linalg.inv(m['cam_to_world']).T).T
    f=-2048*50/36/z
    return np.stack([1024+f*x,576-f*y,f*np.array([.340,.357])],1)
def score(y):return np.round(y,2).tolist()
gain=json.loads((D/'field-probe.json').read_text())
result={}
for j,i in enumerate([3,6]):
    a=measure(image(Path(sys.argv[1])/f'n{3+j:02}.jpg'),targets[j])
    before=measure(image(D/f'frames/uncleared/0{i}.png'),projected(i,D/'frames/uncleared'))
    after=measure(image(D/f'checks/p19bprobe{i}-0{i}.png'),projected(i,D/'frames/uncleared'))
    # Same working sRGB scale. One exposure offset per image cannot be separated from albedo.
    # Fit two log-contrast ratios against cut metal. Tikhonov regularization favours modest changes.
    ratio=lambda x:np.log(x[:,:2]/x[:,2:])
    if j==0:
        step=(after-before)/before
        jac=np.zeros((2,2,3))
        jac[:,0,0]=step[:,0];jac[:,1,1]=step[:,1];jac[:,:,2]=-step[:,2:]
        A=jac.reshape(4,3)
        w=np.clip(np.linalg.solve(A.T@A+.045*np.eye(3),A.T@(ratio(a)-ratio(before)).ravel()),0,1)
        fit={k:round(1+(v-1)*float(t),4) for (k,v),t in zip(gain.items(),w)}
        (D/'field-fit.json').write_text(json.dumps(fit,indent=1)+'\n')
    out=dict(photo=score(a),initial=score(before),trial=score(after))
    for k in ('pr19','r20','r21','r22','r23','r24','r25','r26'):
        frame=D/f'frames/{k}/0{i}.png'
        if frame.exists():out[k]=score(measure(image(frame),projected(i,D/'frames/uncleared')))
    out['log_ratio_mae']={k:round(float(np.abs(ratio(np.array(v))-ratio(a)).mean()),4) for k,v in out.items() if k!='photo'}
    result[str(i)]=out
print(fit,result)
(D/'log/wheel-fit.json').write_text(json.dumps(result,indent=1)+'\n')
