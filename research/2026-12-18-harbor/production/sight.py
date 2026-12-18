"""Check principal subject coverage on the actual trajectory, before evaluating occlusions."""
import numpy as np,json,sys
from pathlib import Path
from finale import close_events
from importlib import import_module
hero=import_module(__import__('os').environ.get('CRANE','finale')).hero
def project(p,eye,aim,mm,roll):
    f=aim-eye;f/=np.linalg.norm(f)
    r=np.cross(f,[0,0,1]);r/=np.linalg.norm(r);u=np.cross(r,f)
    a=np.deg2rad(roll);r,u=r*np.cos(a)+u*np.sin(a),u*np.cos(a)-r*np.sin(a)
    x=p-eye
    d=x@f
    return np.stack([.5+(x@r)/d*mm/36,.5-(x@u)/d*mm/(36*7/16)],axis=-1)
def audit(d):
    s=np.load(d/'physics/state.npz')['state']
    ev=json.loads((d/'physics/events.json').read_text())
    points=[]
    for i in range(6120,7680):
        eye,aim,mm,roll=hero(s,i/120,ev)
        screen=project(s[i,[0,1,2,11,12],:3]+[0,0,1.05],eye,aim,mm,roll)
        points.append(screen)
    return np.asarray(points)
if __name__=='__main__':
    pts=audit(Path(sys.argv[1]))
    for j in range(5):
        v=pts[:,j]
        print(j,v.min(0).round(2),v.max(0).round(2),round(np.all((v>.04)&(v<.96),axis=1).mean(),4))
    for t in [51,54,56.533,57.5,58.9,60,61,63.99]:
        print(t,pts[round(120*(t-51))].round(2).flatten())
