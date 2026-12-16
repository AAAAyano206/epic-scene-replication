#!/usr/bin/env python3
"""Continuous 120 Hz three-car runout with a six-DOF black vehicle."""
from __future__ import annotations
import hashlib,json,math,sys
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT/"research/2026-12-16-contact/physics"))
from solve import solve as planar_solve,rotation  # noqa:E402
FPS=120; FRAMES=2150; DT=1/2400; SUB=20
NAMES=np.asarray(["black","yellow","blue"])

def smooth(a,b,x):
    if x<=a:return 0.
    if x>=b:return 1.
    q=(x-a)/(b-a);return q*q*(3-2*q)
def skew(v):return np.array(((0.,-v[2],v[1]),(v[2],0.,-v[0]),(-v[1],v[0],0.)))
def expm(v):
    a=np.linalg.norm(v)
    if a<1e-12:return np.eye(3)+skew(v)
    k=skew(v/a);return np.eye(3)+math.sin(a)*k+(1-math.cos(a))*k@k
def yrot(y):
    r=np.eye(3);r[:2,:2]=rotation(y);return r
def terrain(x,y):
    # Tapered, rounded yellow separator nose on the left of the open lane.
    wall=-5.12
    if 227.1<y<232.5 and x<wall+.68:
        q=smooth(227.1,232.5,y);l=smooth(0.,.72,wall+.68-x);h=.90*q*l
        e=1e-3;hx=(.90*q*smooth(0.,.72,wall+.68-(x+e))-h)/e
        hy=(.90*smooth(227.1,232.5,y+e)*l-h)/e
        n=np.array((-hx,-hy,1.));n/=np.linalg.norm(n)
        return h,n,2
    return 0.,np.array((0.,0.,1.)),1

class RigidBlack:
    mass=2440.; com=np.array((0.,0.,.79)); inertia0=np.diag((830.,4940.,4720.))
    wheels=np.array(((-.87,1.47,.369),(.87,1.47,.369),(-.87,-1.43,.369),(.87,-1.43,.369)))
    shell=np.array([(x,y,z) for z in (.16,1.63) for y in (-2.20,2.34) for x in (-1.03,1.03)])
    def __init__(self,p,v,yaw,wz):
        self.r=yrot(yaw);self.c=p+self.r @ self.com;self.v=np.r_[v,0.];self.w=np.array((0.,0.,wz))
        self.imp=np.zeros(3);self.phase=np.zeros(4);self.comp=np.zeros(4)
        self.force=np.zeros(3);self.point=np.zeros(3);self.normal=np.array((0.,0.,1.));self.kind=0
        self.frame_impulse=np.zeros(3);self.barrier_impulse=np.zeros(3);self.ground_impulse=np.zeros(3)
        self.scrape_impulse=np.zeros(3)
        self.first={k:None for k in ("barrier_left_front","bottom_edge_touch","ground_side","ground_roof","slide")}
    def origin(self):return self.c-self.r @ self.com
    def pv(self,p):return self.v+np.cross(self.w,p-self.c)
    def begin_frame(self):
        self.frame_impulse[:]=0;self.barrier_impulse[:]=0;self.ground_impulse[:]=0;self.scrape_impulse[:]=0
        self.force[:]=0;self.point[:]=0;self.normal[:]=(0.,0.,1.);self.kind=0
    def add(self,f,p,n,k,F,T,t):
        F+=f;T+=np.cross(p-self.c,f);di=f*DT;self.imp+=di;self.frame_impulse+=di
        if k in (2,3):self.barrier_impulse+=di
        if k in (4,5):
            self.ground_impulse+=di
            tangent=f-n*np.dot(f,n);self.scrape_impulse+=tangent*DT
        if np.linalg.norm(f)>np.linalg.norm(self.force):
            self.force=f.copy();self.point=p.copy();self.normal=n.copy();self.kind=k
        if k==2 and self.first["barrier_left_front"] is None:self.first["barrier_left_front"]=t
        if k==4:
            if self.first["bottom_edge_touch"] is None:self.first["bottom_edge_touch"]=t
            # A low sill corner can graze the road while the car is nearly
            # upright.  Name the side landing only after a genuine >44° tilt.
            if abs(self.r[2,2])<.72 and self.first["ground_side"] is None:self.first["ground_side"]=t
            if self.first["ground_side"] is not None and self.first["slide"] is None and np.linalg.norm(self.pv(p)[:2])>2:self.first["slide"]=t
        if k==5 and self.first["ground_roof"] is None:self.first["ground_roof"]=t
    def step(self,t):
        F=np.array((0.,0.,-self.mass*9.81));T=np.zeros(3);comp=np.zeros(4)
        speed=np.linalg.norm(self.v);F-=.5*1.225*1.10*speed*self.v;T-=850*self.w
        target_x=-3.19-1.33*smooth(6.70,9.15,t)
        target_dx=-1.33*(smooth(6.70,9.15,t+DT)-smooth(6.70,9.15,t))/DT
        steer=np.clip(.030*(self.origin()[0]-target_x)+.018*(self.v[0]-target_dx)-.11*self.w[2],-.075,.075)
        for j,l in enumerate(self.wheels):
            hub=self.origin()+self.r@l;h,n,k=terrain(hub[0],hub[1]);gap=np.dot(hub-[hub[0],hub[1],h],n)-.369
            p=hub-n*.369;pv=self.pv(p)
            # A suspension spring cannot push through the roof after the body
            # has rolled over.  This directional test prevents the common
            # penalty-solver energy injection that launched the provisional run.
            wheel_down=self.r @ np.array((0.,0.,-1.))
            if gap<.055 and np.dot(wheel_down,-n)>.25:
                fn=np.clip(self.mass*9.81/4-185000*gap-12500*min(np.dot(pv,n),0),0,95000)
                comp[j]=np.clip(-gap+self.mass*9.81/4/185000,0,.20)
                wr=self.r@(yrot(steer) if j<2 else np.eye(3));right,front=wr[:,0],wr[:,1]
                lat=np.dot(pv,right);forward=np.dot(pv,front);want=25 if t<8.8 else 0
                ft=-27000*lat*right+np.clip(1250*(want-forward),-13000,6500)*front
                limit=.82*fn
                if np.linalg.norm(ft)>limit:ft*=limit/np.linalg.norm(ft)
                self.add(fn*n+ft,p,n,k,F,T,t)
            self.phase[j]+=max(np.dot(pv,self.r[:,1]),0)/.369*DT
        # Vertical face catches low left body points after the ramp has raised the wheel.
        for l in self.shell:
            p=self.origin()+self.r@l;pv=self.pv(p)
            if 228.7<p[1]<234.5 and -5.50<p[0]<-5.12 and p[2]<1.07:
                depth=-5.12-p[0];n=np.array((1.,0.,0.))
                fn=np.clip(390000*depth-22000*min(np.dot(pv,n),0),0,220000)
                self.add(fn*n,p,n,3,F,T,t)
            if p[2]<0:
                n=np.array((0.,0.,1.));fn=np.clip(-300000*p[2]-22000*min(pv[2],0),0,210000)
                tv=pv.copy();tv[2]=0;fr=-tv/max(np.linalg.norm(tv),.55)*min(.54*fn,6200*np.linalg.norm(tv))
                self.add(fn*n+fr,p,n,5 if l[2]>1 else 4,F,T,t)
                T-=520*self.w
        I=self.r@self.inertia0@self.r.T
        self.v+=F/self.mass*DT;self.w+=np.linalg.solve(I,T-np.cross(self.w,I@self.w))*DT
        self.c+=self.v*DT;self.r=expm(self.w*DT)@self.r
        u,_,vt=np.linalg.svd(self.r);self.r=u@vt;self.comp=comp
        return steer

def lead(t):
    speed=26.8+1.4*smooth(3.2,7.2,t)-4.8*smooth(12,17.9,t)
    y=19+26.8*t+.7*max(t-5.2,0);x=1.65+.30*smooth(7,10.5,t)
    dx=.30*(smooth(7,10.5,t+DT)-smooth(7,10.5,t))/DT;yaw=math.atan2(-dx,speed)
    return np.array((x,y,0.)),np.array((dx,speed,0.)),yaw

def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    HERE.mkdir(parents=True,exist_ok=True)
    # Enough 2,400 Hz states to cover V12's complete native segment.
    old=planar_solve(dt=DT,frames=15776,fps=2400).samples
    shp=(FRAMES,3,3);pos=np.zeros(shp,"f4");rot=np.zeros((FRAMES,3,3,3),"f4")
    vel=np.zeros(shp,"f4");omega=np.zeros(shp,"f4");centres=np.zeros((FRAMES,3,4,3),"f4")
    comp=np.zeros((FRAMES,3,4),"f4");phase=np.zeros_like(comp);steer=np.zeros_like(comp)
    impulse=np.zeros(shp,"f4");force=np.zeros(shp,"f4");point=np.zeros(shp,"f4");normal=np.zeros(shp,"f4")
    kind=np.zeros((FRAMES,3),"i1");radii=np.array((.369,.329,.329),"f4")
    barrier_impulse=np.zeros(shp,"f4");ground_impulse=np.zeros(shp,"f4");scrape_impulse=np.zeros(shp,"f4")
    vehicle_impulse=np.zeros(shp,"f4")
    axles=((1.47,-1.43),(1.35,-1.32),(1.35,-1.32));tracks=(.87,.79,.79);phase_acc=np.zeros((3,4))
    rb=None;yp=None;yv=None;yy=yr=0.;events=[]
    for f in range(FRAMES):
        t=f/FPS;i=min(f*SUB,len(old)-1);ins=old[i]
        if f<=789:
            for q,s in enumerate((ins.black,ins.yellow)):
                pos[f,q,:2]=s.position_m;rot[f,q]=yrot(s.yaw_rad);vel[f,q,:2]=s.velocity_mps;omega[f,q,2]=s.yaw_rate_radps
            previous=old[max(i-SUB,0)]
            grid_impulse=max(float(ins.normal_impulse_ns-previous.normal_impulse_ns),0.)
            if grid_impulse>1e-9:
                n=np.asarray(ins.contact_normal_world,dtype=float);mag=float(ins.normal_force_n)
                jf=np.r_[n*grid_impulse,0.] if n.shape==(2,) else n*grid_impulse
                cf=np.r_[n*mag,0.] if n.shape==(2,) else n*mag
                cp=np.r_[ins.contact_world_m,0.]
                force[f,0]=-cf;force[f,1]=cf;impulse[f,0]=-jf;impulse[f,1]=jf
                vehicle_impulse[f]=impulse[f];point[f,0]=cp;point[f,1]=cp
                normal[f,0]=-np.r_[n,0.] if n.shape==(2,) else -n
                normal[f,1]=-normal[f,0];kind[f,:2]=6
            if f and ins.contact_active and not old[max(i-SUB,0)].contact_active:events.append(dict(type="yellow_side",sample=f,time_s=t,vehicle="black"))
        else:
            if rb is None:
                rb=RigidBlack(np.r_[ins.black.position_m,0],ins.black.velocity_mps,ins.black.yaw_rad,ins.black.yaw_rate_radps)
                rb.phase=phase_acc[0].copy()
                yp=ins.yellow.position_m.copy();yv=ins.yellow.velocity_mps.copy();yy=ins.yellow.yaw_rad;yr=ins.yellow.yaw_rate_radps
            rb.begin_frame()
            for s in range(SUB):laststeer=rb.step((f-1)/FPS+(s+1)*DT)
            pos[f,0]=rb.origin();rot[f,0]=rb.r;vel[f,0]=rb.v;omega[f,0]=rb.w;comp[f,0]=rb.comp;phase[f,0]=rb.phase
            steer[f,0,:2]=laststeer;impulse[f,0]=rb.frame_impulse;force[f,0]=rb.force;point[f,0]=rb.point;normal[f,0]=rb.normal;kind[f,0]=rb.kind
            barrier_impulse[f,0]=rb.barrier_impulse;ground_impulse[f,0]=rb.ground_impulse;scrape_impulse[f,0]=rb.scrape_impulse
            target=-.21*(smooth(6.58,7.10,t)-smooth(9.15,10.55,t))
            yr+=((target-yy)*8.0-3.0*yr)/FPS;yy+=yr/FPS
            wanted=rotation(yy)[:,1]*(26.1-3.2*smooth(12,17.9,t));yv+=(wanted-yv)*min(1,2.7/FPS);yp+=yv/FPS
            pos[f,1,:2]=yp;rot[f,1]=yrot(yy);vel[f,1,:2]=yv;omega[f,1,2]=yr
        bp,bv,by=lead(t);pos[f,2]=bp;vel[f,2]=bv;rot[f,2]=yrot(by)
        for q in range(3):
            a,b=axles[q];local=np.array(((-tracks[q],a,radii[q]),(tracks[q],a,radii[q]),(-tracks[q],b,radii[q]),(tracks[q],b,radii[q])))
            if q==0 and rb is not None and f>789:local=rb.wheels.copy();local[:,2]+=comp[f,0]
            centres[f,q]=pos[f,q]+local@rot[f,q].T
            if f:phase_acc[q]+=np.linalg.norm(pos[f,q,:2]-pos[f-1,q,:2])/radii[q]
            if not(q==0 and rb is not None and f>789):phase[f,q]=phase_acc[q]
    assert rb is not None
    for name,t in rb.first.items():
        if t is not None:events.append(dict(type=name,sample=round(t*FPS),time_s=round(t,6),vehicle="black"))
    if rb.first["ground_roof"] is not None:
        t=rb.first["ground_roof"];events.append(dict(type="roof_impact",sample=round(t*FPS),time_s=round(t,6),vehicle="black"))
    split=np.flatnonzero(pos[:,1,1]>169.0)
    if len(split):events.append(dict(type="split",sample=int(split[0]),time_s=round(split[0]/FPS,6),vehicle="yellow"))
    speed=np.linalg.norm(vel[:,0],axis=1);rest=np.flatnonzero((np.arange(FRAMES)/FPS>12)&(speed<.8))
    if len(rest):events.append(dict(type="rest",sample=int(rest[0]),time_s=round(rest[0]/FPS,6),vehicle="black"))
    events.sort(key=lambda e:e["sample"])
    np.savez_compressed(HERE/"motion.npz",fps=np.int32(FPS),frame_count=np.int32(FRAMES),time=np.arange(FRAMES,dtype="f4")/FPS,
      vehicle_names=NAMES,axis=np.asarray("world +X right, +Y forward, +Z up; local +x right, +y forward, +z up"),
      pos=pos,rot=rot,lin_vel=vel,ang_vel=omega,wheel_centres=centres,wheel_compression=comp,wheel_phase=phase,
      steering=steer,tyre_radius=radii,contact_impulse=impulse,contact_force=force,contact_point=point,contact_normal=normal,contact_kind=kind,
      barrier_impulse=barrier_impulse,barrier_force=barrier_impulse*FPS,body_ground_impulse=ground_impulse,body_ground_force=ground_impulse*FPS,
      scrape_impulse=scrape_impulse,scrape_force=scrape_impulse*FPS,vehicle_contact_impulse=vehicle_impulse,vehicle_contact_force=vehicle_impulse*FPS)
    barrier=dict(left_wall_x_m=-5.12,nose_start_y_m=227.1,ramp_end_y_m=232.5,height_m=.90,ramp_inner_x_m=-4.44)
    road=dict(schema="runout-road-v1",axis="world +X right, +Y forward, +Z up",main_deck_x_m=[-5.12,3.80],
      split_begin_y_m=169.0,right_branch_x_m=[-0.5,19.0],right_branch_centreline_x_m=16.90,
      yellow_centreline_yx_m=[[164.78,.61],[171.55,.57],[180.27,.59],[188.95,1.01],[199.72,2.40],[210.36,4.51],[220.96,6.89],[231.58,9.25],[242.21,11.52],[252.87,13.69],[274.39,16.60],[306.97,16.91],[339.50,16.89],[381.73,16.90],[450.66,16.90]],
      separator_wall_end_y_m=234.5,separator_visual_taper_end_y_m=236.5,runout_clear_zone_xy_m=[[-6.0,234.5],[0.0,275.0]],barrier=barrier,
      contact_kind={"1":"tyre/road or tyre/ramp support","2":"separator ramp","3":"separator vertical face","4":"body side/ground","5":"roof/ground","6":"vehicle/vehicle"})
    (HERE/"road.json").write_text(json.dumps(road,ensure_ascii=False,indent=2)+"\n")
    (HERE/"events.json").write_text(json.dumps(dict(schema="runout-120hz-events-v1",events=events,barrier=barrier),ensure_ascii=False,indent=2)+"\n")
    roll=np.degrees(np.unwrap(np.arctan2(rot[:,0,2,0],rot[:,0,2,2])))
    summary=dict(schema="runout-120hz-three-car-v1",fps=FPS,frames=FRAMES,duration_s=FRAMES/FPS,integration_hz=2400,events=events,
      black=dict(maximum_roll_deg=float(np.max(np.abs(roll))),final_speed_mps=float(speed[-1]),maximum_wheel_compression_m=float(comp[:,0].max()),maximum_contact_force_n=float(np.linalg.norm(force[:,0],axis=1).max())))
    summary["output_sha256"]=digest(HERE/"motion.npz")
    (HERE/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n");print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":main()
