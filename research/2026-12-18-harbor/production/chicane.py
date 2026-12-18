"""An out-of-sample chicane on the port service road. Edit target points only."""
from pathlib import Path
import numpy as np,sys,json
H=Path(__file__).resolve().parents[1]
S=H.parent/'2026-12-17-switchyard'
sys.path[:0]=[str(H/x) for x in ('contact','coupled','dynamics')]+[str(S/x) for x in ('stunt','physics')]
import contact_solver,pickup_solver
W=H.parents[1]/'.runtime/harbor'
def offset(x,scale=4.15):
    u=np.clip((x-19.)/116,0,1)
    return scale*np.sin(2*np.pi*u)*np.sin(np.pi*u)**1.3
def solve(dst,scale):
    _,world=contact_solver.install_model_patch()
    config=json.loads((H/'contact/config.json').read_text())
    m=world.World(W/'contact/final/contact.so',{'exit':config['exit_assist']})
    m.reset();m.set_pair(config['interceptors'])
    pickup_solver.add_final_bend_separation(m,float(config['final_bend_extra_separation_m']))
    x,y=m.ctrl[:,:2].T
    k=(x>19.)&(x<135.)&(abs(y-300.)<10)
    delta=offset(x[k],scale)
    m.ctrl[k,1]+=delta;m.ctrl[k,3]+=delta
    summary=m.advance(64,True);m.export(dst,summary)
    s=np.load(dst/'state.npz')['state']
    q=s[18*120:24*120,:3]
    print(k.sum(),len(q))
    print('x,y,yaw',np.round(q[::120,:,0:4:3]*[1,57.3],1).reshape(6,6))
    print('yaw',q[:,:,3].min(0)*57.3,q[:,:,3].max(0)*57.3)
    print('distance from road centre', abs(q[:,:,1]-300-offset(q[:,:,0],scale)).max(0))
    print('tow distances',np.linalg.norm(q[:,:2,:2]-q[:,2:3,:2],axis=2).min(0))
if __name__=='__main__':solve(Path(sys.argv[1]),float(sys.argv[2]))
