"""Isolate the two interceptors and the real towing rig for short contact trials."""
from pathlib import Path
import os, ctypes as C,sys,math,re,json
import numpy as np
import mujoco as mj
from scipy.spatial.transform import Rotation as Rot
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'physics'))
import simulate as sim
def val(a):return a.ctypes.data
def shoe_xml(xml):
    # Raked skid edges welded to the towing platform. The same shape is rendered.
    bevel=[]
    for i in [-1,1]:
        for axis in [0,1]:
            pos=[0.,0.,-1.23];pos[axis]=(1.75 if axis==0 else 1.7)*i
            rot=[0.,0.,0.];rot[1-axis]=.43*i*(1 if axis==0 else -1)
            size=[1.61,1.57,.055];size[axis]=.31
            v=lambda a:" ".join(map(str,a))
            bevel.append(f'<geom type="box" name="skid{len(bevel)}" size="{v(size)}" pos="{v(pos)}" euler="{v(rot)}" contype="16" conaffinity="8" friction=".68 .032 .005" density="0" solref=".007 1.36"/>')
    return xml.replace('<geom name="vault_geom"', "\n".join(bevel)+'\n<geom name="vault_geom"')
def mkxml():
    xml=re.sub('    <body name="police[0-7]".*?</body>','',sim.model_xml(),flags=re.S)
    # Only the lower scrape shoe can get underneath a wheel. Geometry stays inside
    # the exposed skid extension on both sides of the steel vault.
    xml=shoe_xml(xml)
    return xml
class Search:
    def __init__(self,state,lib,t0,t1):
        self.lib=C.CDLL(lib);self.fn=self.lib.trial
        self.fn.argtypes=[C.c_void_p]*4+[C.c_int]+[C.c_void_p]*2;self.fn.restype=None
        self.state=state;self.t0=t0
        self.n=int(round((t1-t0)*240))
        self.m=m=mj.MjModel.from_xml_string(mkxml());self.d=d=mj.MjData(m)
        assert m.nbody==6,(m.nbody,m.nq)
        i=round(t0*120)
        def xyz(a):
            R=Rot.from_euler("xyz",a[:,[4,5,3]])
            x=a[:,:3].copy();x[2]+=R[2].apply([0,0,1.4])
            return x,R
        x,r=xyz(state[i,:3]);x0,r0=xyz(state[i-1,:3]);x1,r1=xyz(state[i+1,:3])
        self.q=np.c_[x,r.as_quat()[:,[3,0,1,2]]].ravel()
        self.v=np.c_[(x1-x0)*60,(r0.inv()*r1).as_rotvec()*60].ravel()
        self.steers=list(state[i,:2,7])
        self.control=np.zeros((self.n,4))
        for j in range(0,self.n,2):
            a=state[i+j//2]
            s=.5*(sim.project_s(a[0])+sim.project_s(a[1]))
            _,sep,v=sim.hero_targets(s/19.8)
            for k in range(2):
                dx,dy=sim.route_target(s,sep*(2*k-1))-a[k,:2]
                self.control[j:j+2,k*2:k*2+2]=[math.atan2(-dx,dy),v]
        self.control=np.ascontiguousarray(self.control)
    def run(self,A,B,detail=False,curb=None):
        # A,B contain centre, heading and actual speed at the start of the search window.
        m,d=self.m,self.d
        if curb is not None:m.geom('north_trip_curb').pos[1]=curb
        mj.mj_resetData(m,d)
        d.qpos[:21]=self.q;d.qvel[:18]=self.v
        args=[*self.steers,sim.ROPE_REST]
        for j,(x,y,yaw,v) in enumerate((A,B)):
            n=3+j
            d.qpos[n*7:n*7+7]=[x,y,.02245,math.cos(.5*yaw),0,0,math.sin(.5*yaw)]
            d.qvel[n*6:n*6+2]=[-v*math.sin(yaw),v*math.cos(yaw)]
            args.extend([yaw,v*(1+(85+1.45*v)/4275)])
        arg=np.array(args,float);out=np.zeros(12)
        trace=np.zeros(((self.n+1)//2,5,6)) if detail else None
        self.fn(m._address,d._address,val(self.control),val(arg),self.n,val(out),val(trace) if detail else None)
        return (out,trace) if detail else out
if __name__=='__main__':
    state=np.load(sys.argv[1])['state'];trial=Search(state,sys.argv[2],float(sys.argv[3]),float(sys.argv[4]))
    out,tr=trial.run([440,652,np.pi/2,0],[453,652,np.pi/2,0],True)
    for i in range(0,len(tr),30):
        a=tr[i]
        print('%.2f'%(trial.t0+i/120),' '.join('%.2f,%.2f/%.0f:%.1f'%(b[0],b[1],np.rad2deg(b[3]),b[5])for b in a[:3]))
