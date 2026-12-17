"""Full 240 Hz vehicle solve, constant world. Search shortcuts are never used to assemble frames."""
from search import *
import time
from pathlib import Path
import math
TAU=math.pi; pi=TAU
NAMES=['gold','blue','vault']+[f'police{i}' for i in range(10)]
FAR=[[343.,532.,0.,55.,21.],[349.,513.,0.,55.,21.]]
def slowstep(v,a,b):
    u=((v-a)/(b-a)).clip(0,1)
    return u*u*(3-2*u)
def commands(speed=25,bendspeed=10,sep=3.05,diverge=.32,early=60,late=105,split=0,lead=0):
    R=sim.ROUTE;rs=sim.ROUTE_S
    road=np.c_[R,rs]
    s=np.arange(0,rs[-1]+1,.05)
    w=lambda a,b,c,d:slowstep(s,a,b)*(1-slowstep(s,c,d))
    bend=sum(w(x-early,x-35,x+30,x+late) for x in sim.BEND_CENTRES)
    v=speed-(speed-bendspeed)*bend
    split1=split*(w(55,103,156,201)+w(325,380,442,510)+w(700,740,790,815))
    apart=sep-diverge*bend+1.35*w(891,930.6,1049.4,1108.8)+split1
    def aim(at,offset):
        at=at.clip(0,rs[-1]-.001);i=np.searchsorted(rs,at,'right')-1
        tg=(R[i+1]-R[i])/sim.ROUTE_SEG[i,None]
        return R[i]+tg*(at-rs[i])[:,None]+np.c_[tg[:,1],-tg[:,0]]*np.array(offset).reshape(-1,1)
    d=lead*(w(275,292,320,328)-w(600,617,645,653)+w(925,942,970,978))
    return road,np.c_[aim(s+20,-apart),aim(s+20,apart),v+d,v-d,aim(s+21,-4.45),aim(s+21,4.45)]
def options():
    return dict(speed=25,bendspeed=10,sep=3.05,diverge=.32,early=60,late=105,split=0,lead=0)
class World:
    def __init__(self,lib,params=None):
        self.lib=C.CDLL(str(lib));self.fn=self.lib.live
        self.fn.argtypes=[C.c_void_p]*2+[C.c_int]*3+[C.c_void_p]*8;self.fn.restype=None
        params=dict(params or {}); self.exit=params.pop("exit",[0,0,0,0]);self.road,self.ctrl=commands(**params)
        xml=shoe_xml(sim.model_xml())
        m=mj.MjModel.from_xml_string(xml);self.m=m;self.d=mj.MjData(m)
        assert m.nbody==14
        self.op=np.array([[-pi/2,3.,6.56,16],[pi/2,3.1,6.63,16],[0.,21,24.63,16],[pi,21.13,24.88,16],[-pi/2,39.9,43.47,16],[pi/2,40,43.64,16],[0,55,65,25],[0,55,65,25]],float)
        self.start=np.array([[-52,150],[52,153],[168,248],[171,352],[288,470],[392,473]],float)
    def reset(self):
        d=self.d;m=self.m
        mj.mj_resetData(m,d)
        self.h=np.zeros(52);self.time=0
        for i,speed in enumerate([20.5,20.5,20.5,23.,24.]):d.qvel[6*i+1]=speed
        for j,p in enumerate(self.start):
            i=j+5
            d.qpos[i*7:i*7+2]=p
        self.set_pair([[448,650,pi/2,67,0],[467,649,pi/2,67,0]])
    def set_pair(self,pair):
        for j,(x,y,yaw,dispatch,speed) in enumerate(pair):
            i=(11+j)*7
            self.d.qpos[i:i+2]=[x,y];self.d.qpos[i+3:i+7]=[math.cos(yaw/2),0,0,math.sin(yaw/2)]
            self.op[6+j]=[yaw,dispatch,70.,speed*(1+(85+speed*1.45)/4275.)]
    def advance(self,end=64,write=False):
        n=round(end*240)
        args=np.r_[self.op.ravel(),sim.ROPE_REST,self.exit]
        if write:
            self.pose=np.zeros((n//2+1,13,11));self.rope=np.zeros((n//2+1,4));self.pulses=np.zeros((n+1,13,13,5))
        summary=np.zeros(15)
        self.fn(self.m._address,self.d._address,self.time,n+int(write),len(self.road),val(self.road),val(self.ctrl),val(args),val(self.h),
            val(self.pose) if write else None,val(self.rope) if write else None,val(self.pulses) if write else None,val(summary))
        self.time=n
        return summary
    def snap(self):
        self.save=self.d.__copy__();self.savetime=self.time;self.h0=self.h.copy()
    def reset_pair(self,pan):
        self.d=self.save.__copy__();self.h=self.h0.copy();self.time=self.savetime;self.set_pair(pan)
    def events(self):
        events=[]
        for i in range(13):
            for j in range(i+1,13):
                c=self.pulses[:,i,j];hit=np.where(c[:,0]>0)[0]
                if not len(hit):continue
                for ids in np.split(hit,np.where(np.diff(hit)>20)[0]+1):
                    impulse=c[ids,0].sum()
                    if impulse<700:continue
                    f=ids[c[ids,1].argmax()]
                    events.append(dict(t=round(ids[0]/240,4),end=round(ids[-1]/240,4),a=NAMES[i],b=NAMES[j],point=c[f,2:].round(4).tolist(),impulse=round(float(impulse),2),peak_step_impulse=round(float(c[f,1]),2)))
        return sorted(events,key=lambda e:e['t'])
    def export(self,dest,z):
        d=Path(dest);d.mkdir(parents=True,exist_ok=True)
        a=self.pose.copy();a[:,:,[3,5]]=np.unwrap(a[:,:,[3,5]],axis=0)
        half=np.array([[1.05,2.6,1.9]]*2+[[1.55,1.5,2.8]]+[[.99,2.525,1.6]]*10)
        r=Rot.from_euler('yxz',a[:,:,[5,4,3]].reshape(-1,3)).as_matrix().reshape(len(a),13,3,3)
        hz=120
        bottom=np.full(a.shape[:2],np.inf)
        for upper in [0,1]:
            hc=half*np.array([.39,.31,.25] if upper else [.47,.47,.0])
            hc[:,0:2]*=[2,2]
            if not upper:hc[:,2]=.3
            hc[2]=[1.55,1.50,1.40]
            center=np.zeros((13,3));center[:,2]=half[:,2]*.67 if upper else .72
            if upper:center[:,1]=.15
            center[2]=[0,0,1.4]
            valz=a[:,:,2]+(r[:,:,2]*center).sum(2)-(np.abs(r[:,:,2])*hc).sum(2)
            bottom=np.minimum(bottom,valz)
        dist=self.rope[:,2:];rest=sim.ROPE_REST;tens=self.rope[:,:2];slack=np.maximum(0,rest-dist)
        mins=np.full(10,np.inf)
        for i in range(2):
            p=a[:,i,:3]+r[:,i]@[0,-2.64,.54];q=a[:,2,:3]+r[:,2]@[(2*i-1)*1.22,1.53,.55]
            v=q-p;de=a[:,3:,:3]-p[:,None];t=((de*v[:,None]).sum(-1)/(v*v).sum(-1)[:,None]).clip(0,1)
            mins=np.minimum(mins,np.min(np.linalg.norm(de-v[:,None]*t[:,:,None],axis=-1),0))
        np.savez_compressed(d/'state.npz',state=a.astype('f'),tension=tens.astype('f'),rope_distance=dist.astype('f'),rope_slack=slack.astype('f'),collision_min_z=bottom.astype('f'),rope_rest=np.float32(rest),hz=np.int32(hz),names=np.array(NAMES))
        events=self.events()
        report=sim.audit(a,tens,dist,slack,bottom,events,mins,NAMES)
        report['contact_window']=dict(zip(['first','second','impulse_a','impulse_b','angle_a','angle_b','height_a','height_b','truck_clips','line_overlap','line_max','exit_speed','approach_contact','truck_vault_impulse','cross_street_offset'],z.tolist()))
        for n,x in [('events',events),('audit',report)]: (d/(n+'.json')).write_text(json.dumps(x,indent=2)+'\n')
if __name__=='__main__':
    s=time.time()
    W=World(sys.argv[1],json.loads(sys.argv[3]) if len(sys.argv)>3 else None)
    W.reset()
    if len(sys.argv)>4:W.set_pair(json.loads(Path(sys.argv[4]).read_text())['pair'])
    z=W.advance(64,True);print('elapsed',time.time()-s,'summary',z.round(3).tolist(),flush=True)
    print('vault',W.pose[::480,2,:2].round(1).tolist(),flush=True)
    print('events',[(e['t'],e['a'],e['b'],e['impulse']) for e in W.events()],flush=True)
    W.export(sys.argv[2],z)
