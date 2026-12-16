#!/usr/bin/env python3
"""V15 bidirectionally coupled BIW cage and six-DOF rollover solver."""
from __future__ import annotations
import hashlib,importlib.util,json,math,os
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];V13_DIR=ROOT/"research/2026-12-16-runout/physics"
OUT_DIR=Path(os.environ.get("BREAKWATER_PHYSICS_OUTPUT_DIR",HERE))
spec=importlib.util.spec_from_file_location("v13_physics",V13_DIR/"solve.py");v13=importlib.util.module_from_spec(spec)
assert spec.loader is not None;spec.loader.exec_module(v13)
FPS,FRAMES,DT,SUB=120,2150,1/2400,20

def make_cage():
    xs,ys,zs=np.linspace(-.96,.96,5),np.linspace(-2.22,2.22,9),np.linspace(.28,1.88,5)
    rest=np.array([(x,y,z) for z in zs for y in ys for x in xs],float);ids=np.arange(225).reshape(5,9,5);edges=[]
    for z in range(5):
      for y in range(9):
       for x in range(5):
        n=int(ids[z,y,x])
        if x<4:edges.append((n,int(ids[z,y,x+1])))
        if y<8:edges.append((n,int(ids[z,y+1,x])))
        if z<4:edges.append((n,int(ids[z+1,y,x])))
    edges=np.asarray(edges,"i4");length=np.linalg.norm(rest[edges[:,1]]-rest[edges[:,0]],axis=1)
    return rest,edges,length
REST,EDGES,EDGE_REST=make_cage();GRID=np.arange(225).reshape(5,9,5)

# Explicit body-in-white load paths.  The compact 5 x 9 x 5 lattice remains
# the renderer contract.  These members add roof rails, roof bows, A/B/C
# pillars, rocker rails, floor crossmembers and the central tunnel to the
# constitutive model instead of treating every lattice edge as equivalent.
def make_frame_members():
    items=[]
    def chain(name,nodes):
      items.extend((name,int(a),int(b)) for a,b in zip(nodes,nodes[1:]))
    for x,label in ((0,"left"),(4,"right")):
      chain("roof_rail_"+label,[GRID[4,y,x] for y in range(9)])
      chain("rocker_"+label,[GRID[0,y,x] for y in range(9)])
      for y,pillar in ((2,"a"),(4,"b"),(6,"c")):
        chain(pillar+"_pillar_"+label,[GRID[z,y,x] for z in range(5)])
    for y,name in ((2,"front"),(4,"centre"),(6,"rear")):
      chain("roof_bow_"+name,[GRID[4,y,x] for x in range(5)])
      chain("floor_crossmember_"+name,[GRID[0,y,x] for x in range(5)])
    chain("central_tunnel",[GRID[0,y,2] for y in range(9)])
    for y,name in ((2,"front"),(4,"centre"),(6,"rear")):
      items.extend((("roof_diagonal_"+name,int(GRID[4,y,0]),int(GRID[3,y,2])),
                    ("roof_diagonal_"+name,int(GRID[3,y,2]),int(GRID[4,y,4]))))
    names=np.asarray([x[0] for x in items],dtype="U40")
    edges=np.asarray([(x[1],x[2]) for x in items],dtype="i4")
    return names,edges,np.linalg.norm(REST[edges[:,1]]-REST[edges[:,0]],axis=1)
FRAME_MEMBER_NAMES,FRAME_EDGES,FRAME_REST=make_frame_members()
SURFACE=np.unique(np.concatenate((GRID[0].ravel(),GRID[-1].ravel(),GRID[:,0].ravel(),GRID[:,-1].ravel(),GRID[:,:,0].ravel(),GRID[:,:,-1].ravel())))
CONTACT_NODES=np.asarray([GRID[z,y,x] for z in (0,4) for y in (0,8) for x in (0,4)],dtype=np.int32)
BOTTOM_NODES=np.asarray([GRID[0,y,x] for y in (0,8) for x in (0,4)],dtype=np.int32)
BOTTOM_BASE=np.asarray([(x,y,.16) for y in (-2.20,2.34) for x in (-1.03,1.03)],dtype=float)
ASSET_VERTICES=np.load(ROOT/"research/2026-12-16-breakwater/asset/outputs/black-suv/render-mesh.npz")["position"]
UPPER_VERTICES=np.unique(ASSET_VERTICES[ASSET_VERTICES[:,2]>1.30],axis=0).astype(float)
ROOF_VERTICES=UPPER_VERTICES
def cage_binding(points):
    unit=np.clip((points-[-.96,-2.22,.28])/[1.92,4.44,1.60],0,1)*[4,8,4]
    lower=np.minimum(unit.astype(int),[3,7,3]);fraction=unit-lower;corner=np.indices((2,2,2)).reshape(3,8).T
    indices=(lower[:,None,:]+corner) @ np.array([1,5,45]);weights=np.prod(np.where(corner,fraction[:,None,:],1-fraction[:,None,:]),axis=2)
    return indices,weights
UPPER_BINDING,UPPER_WEIGHTS=cage_binding(UPPER_VERTICES);ROOF_BINDING,ROOF_WEIGHTS=cage_binding(ROOF_VERTICES)

class CageBlack(v13.RigidBlack):
 def __init__(self,p,velocity,yaw,wz,coupled,plastic,damage,phase,break_feedback=True):
    super().__init__(p,velocity,yaw,wz);self.coupled=coupled;self.plastic=plastic.copy();self.damage=damage.copy()
    self.broken=np.zeros(len(EDGES),bool);self.phase=phase.copy();self.max_penetration=0.
    self.node_break_fraction=np.zeros(225);self.break_feedback=break_feedback
    self.frame_broken=np.zeros(len(FRAME_EDGES),bool);self.frame_yield=np.zeros(len(FRAME_EDGES))
 def local_cage(self):return REST+self.plastic
 def upper_local(self):return UPPER_VERTICES+np.einsum("nkj,nk->nj",self.plastic[UPPER_BINDING],UPPER_WEIGHTS)
 def roof_local(self):return ROOF_VERTICES+np.einsum("nkj,nk->nj",self.plastic[ROOF_BINDING],ROOF_WEIGHTS)
 def deform(self,local_contact,world_force):
    if not self.coupled:return
    delta=REST-local_contact;weight=np.exp(-np.einsum("ij,ij->i",delta,delta)/.32);weight[weight<.025]=0
    local_force=self.r.T @ world_force;compliance=6.0e-6*(1+1.5*self.damage+1.65*self.node_break_fraction)
    self.plastic+=weight[:,None]*compliance[:,None]*local_force[None,:]*DT
    # Roof impact follows the real BIW's rails, bows and pillars.  It produces
    # a permanent asymmetric crease and pulls the upper door aperture inward.
    # The 127 mm scale comes from the IIHS / FMVSS 216A reporting envelope,
    # while this dynamic film model is intentionally allowed to continue past
    # it.  It is a visual dynamics model, not a compliance calculation.
    if local_contact[2]>1.24 and local_force[2]<0:
      side=-1. if local_contact[0]<0 else 1.
      upper=np.clip((REST[:,2]-1.02)/.86,0,1)
      along=np.exp(-((REST[:,1]-local_contact[1])/1.02)**2)
      across=np.exp(-((REST[:,0]-local_contact[0])/.92)**2)
      load=np.clip(-local_force[2],0,155000)*DT
      roof=upper*along*(.30+.70*across)
      self.plastic[:,2]-=roof*load*8.7e-6*(.56+.44*self.damage)
      aperture=upper*along*np.clip((np.abs(REST[:,0])-.34)/.62,0,1)
      self.plastic[:,0]-=side*aperture*load*3.2e-6*(.44+.56*self.damage)
      # The opposite rail is held by roof bows and moves less, preserving a
      # readable folded edge instead of lowering the complete roof as a slab.
      opposite=(np.sign(REST[:,0])!=np.sign(local_contact[0]))& (np.abs(REST[:,0])>.52)
      self.plastic[opposite,2]*=.9975
    mag=np.linalg.norm(self.plastic,axis=1);self.plastic*=np.minimum(1.,.225/np.maximum(mag,1e-12))[:,None]
    self.damage=np.maximum(self.damage,np.clip(mag/.205,0,1))
 def update_breakage(self):
    current=self.local_cage();strain=np.abs(np.linalg.norm(current[EDGES[:,1]]-current[EDGES[:,0]],axis=1)/EDGE_REST-1)
    edge_damage=.5*(self.damage[EDGES[:,0]]+self.damage[EDGES[:,1]])
    self.broken|=(strain>.16)|(edge_damage>.82)
    broken_degree=np.bincount(EDGES[self.broken].ravel(),minlength=225);total_degree=np.bincount(EDGES.ravel(),minlength=225)
    frame=self.local_cage();frame_strain=np.abs(np.linalg.norm(frame[FRAME_EDGES[:,1]]-frame[FRAME_EDGES[:,0]],axis=1)/FRAME_REST-1)
    self.frame_yield=np.maximum(self.frame_yield,np.clip((frame_strain-.035)/.18,0,1))
    self.frame_broken|=(frame_strain>.245)|(self.frame_yield>.985)
    frame_degree=np.bincount(FRAME_EDGES[self.frame_broken].ravel(),minlength=225)
    frame_total=np.bincount(FRAME_EDGES.ravel(),minlength=225)
    if self.break_feedback:
      self.node_break_fraction=np.maximum(broken_degree/np.maximum(total_degree,1),
                                           .72*frame_degree/np.maximum(frame_total,1))
 def step(self,t):
    F=np.array((0.,0.,-self.mass*9.81));T=np.zeros(3);speed=np.linalg.norm(self.v);F-=.5*1.225*1.10*speed*self.v;T-=850*self.w
    origin=self.origin();target_x=-3.19-1.33*v13.smooth(6.70,9.15,t);target_dx=-1.33*(v13.smooth(6.70,9.15,t+DT)-v13.smooth(6.70,9.15,t))/DT
    steer=np.clip(.030*(origin[0]-target_x)+.018*(self.v[0]-target_dx)-.11*self.w[2],-.075,.075);compression=np.zeros(4)
    for j,local in enumerate(self.wheels):
      hub=origin+self.r @ local;height,normal,kind=v13.terrain(hub[0],hub[1]);gap=np.dot(hub-(hub[0],hub[1],height),normal)-.369
      point=hub-normal*.369;pv=self.pv(point);wheel_down=self.r @ np.array((0.,0.,-1.))
      if gap<.055 and np.dot(wheel_down,-normal)>.25:
        fn=np.clip(self.mass*9.81/4-185000*gap-12500*min(np.dot(pv,normal),0),0,95000);compression[j]=np.clip(-gap+self.mass*9.81/4/185000,0,.20)
        wr=self.r @ (v13.yrot(steer) if j<2 else np.eye(3));right,front=wr[:,0],wr[:,1];lat,forward=np.dot(pv,right),np.dot(pv,front);wanted=25 if t<8.8 else 0
        tangent=-27000*lat*right+np.clip(1250*(wanted-forward),-13000,6500)*front;limit=.82*fn
        if np.linalg.norm(tangent)>limit:tangent*=limit/np.linalg.norm(tangent)
        self.add(fn*normal+tangent,point,normal,kind,F,T,t)
      self.phase[j]+=max(np.dot(pv,self.r[:,1]),0)/.369*DT
    cage=self.local_cage();bottom_local=BOTTOM_BASE+self.plastic[BOTTOM_NODES];roof_local=self.roof_local();upper_local=self.upper_local()
    envelope=bottom_local if self.r[2,2]>.35 else np.concatenate((bottom_local,upper_local))
    pre_z=(origin+envelope @ self.r.T)[:,2];pre_min=float(pre_z.min())
    if pre_min<-.018:
      self.c[2]+=-.018-pre_min;self.v[2]=max(self.v[2],0.);origin=self.origin()
    for contact_index,node in enumerate(BOTTOM_NODES):
      structure_local=cage[node];local=bottom_local[contact_index];point=origin+self.r @ local;pv=self.pv(point)
      if 228.7<point[1]<234.5 and -5.50<point[0]<-5.12 and point[2]<1.10:
        depth=-5.12-point[0];normal=np.array((1.,0.,0.));fn=np.clip(52000*depth-4200*min(np.dot(pv,normal),0),0,42000);reaction=fn*normal
        self.add(reaction,point,normal,3,F,T,t);self.deform(structure_local,reaction)
      if point[2]<0:
        depth=-point[2];self.max_penetration=max(self.max_penetration,depth);normal=np.array((0.,0.,1.));contact_kind=4
        fn=np.clip(300000*depth-22000*min(pv[2],0),0,210000)
        tv=pv.copy();tv[2]=0;friction=-tv/max(np.linalg.norm(tv),.55)*min(.54*fn,6200*np.linalg.norm(tv));reaction=fn*normal+friction
        self.add(reaction,point,normal,contact_kind,F,T,t);self.deform(structure_local,reaction);T-=520*self.w
    if self.r[2,2]<=.35:
      roof_world=origin+roof_local @ self.r.T;candidate=np.flatnonzero(roof_world[:,2]<.004)
      selected=[];contact_limit=2 if self.r[2,2]>-.60 else 8
      for index in candidate[np.argsort(roof_world[candidate,2])]:
        if all(np.linalg.norm(roof_local[index,:2]-roof_local[old,:2])>.28 for old in selected):selected.append(int(index))
        if len(selected)==contact_limit:break
      for index in selected:
        local=roof_local[index];point=roof_world[index];pv=self.pv(point);depth=max(-point[2],0.);self.max_penetration=max(self.max_penetration,depth);normal=np.array((0.,0.,1.))
        roof_flat=self.r[2,2]<-.60
        if roof_flat:fn=np.clip(220000*depth-15000*min(pv[2],0),0,150000)
        else:fn=np.clip(47000*depth-4800*min(pv[2],0),0,39000)
        tv=pv.copy();tv[2]=0;friction=-tv/max(np.linalg.norm(tv),1e-6)*min(.68*fn,18000*np.linalg.norm(tv));reaction=fn*normal+friction
        self.add(reaction,point,normal,5,F,T,t);self.deform(local,reaction);T-=520*self.w
      # Once the deformed roof has settled nearly flat, several rails and bows
      # share a broad sliding patch.  Point contacts alone under-estimate that
      # distributed Coulomb drag after the roof has crushed away from its
      # original envelope, so integrate one resultant at the structural cell.
      if self.r[2,2]<-.92 and roof_world[:,2].min()<.085:
        planar=self.v.copy();planar[2]=0.;planar_speed=np.linalg.norm(planar)
        if planar_speed>.015:
          drag=-planar/planar_speed*min(.20*self.mass*9.81,self.mass*planar_speed/(6*DT))
          F+=drag
        T-=1350*(self.w-self.r[:,2]*np.dot(self.w,self.r[:,2]))
      if selected and self.r[2,2]<-.50:
        up=self.r[:,2];target=np.array((0.,0.,-1.));tilt_rate=self.w-up*np.dot(self.w,up)
        T+=90000*np.cross(up,target)-18000*tilt_rate
    I=self.r @ self.inertia0 @ self.r.T;self.v+=F/self.mass*DT;self.w+=np.linalg.solve(I,T-np.cross(self.w,I @ self.w))*DT
    self.c+=self.v*DT;self.r=v13.expm(self.w*DT) @ self.r;u,_,vt=np.linalg.svd(self.r);self.r=u @ vt;self.comp=compression
    bottom_after=BOTTOM_BASE+self.plastic[BOTTOM_NODES];upper_after=self.upper_local();envelope_after=bottom_after if self.r[2,2]>.35 else np.concatenate((bottom_after,upper_after))
    world_z=(self.origin()+envelope_after @ self.r.T)[:,2];minimum=float(world_z.min())
    if minimum<-.018:
      self.c[2]+=-.018-minimum;self.v[2]=max(self.v[2],0.)
    return float(steer)

def precrush(base):
    plastic=np.zeros_like(REST);damage=np.zeros(225);track=np.empty((790,225,3),"f4");damage_track=np.empty((790,225),"f4")
    for frame in range(790):
      impulse=np.asarray(base["vehicle_contact_impulse"][frame,0],float)
      if np.linalg.norm(impulse)>0:
        local_impulse=np.asarray(base["rot"][frame,0],float).T @ impulse;target=np.array((.96,1.78,.73));delta=REST-target;weight=np.exp(-np.einsum("ij,ij->i",delta,delta)/.30)
        plastic+=weight[:,None]*1.55e-5*local_impulse[None,:];mag=np.linalg.norm(plastic,axis=1);damage=np.maximum(damage,np.clip(mag/.15,0,1))
      track[frame]=REST+plastic;damage_track[frame]=damage
    return plastic,damage,track,damage_track

def simulate(coupled,base,initial_plastic,initial_damage,break_feedback=True):
    pos=np.asarray(base["pos"][:,0],float).copy();rot=np.asarray(base["rot"][:,0],float).copy();vel=np.asarray(base["lin_vel"][:,0],float).copy();omega=np.asarray(base["ang_vel"][:,0],float).copy()
    compression=np.asarray(base["wheel_compression"][:,0],float).copy();phase=np.asarray(base["wheel_phase"][:,0],float).copy();steering=np.asarray(base["steering"][:,0],float).copy()
    cage=np.empty((FRAMES,225,3),"f4");plastic_track=np.empty_like(cage);damage_track=np.empty((FRAMES,225),"f4");broken_track=np.zeros((FRAMES,len(EDGES)),"u1")
    frame_yield_track=np.zeros((FRAMES,len(FRAME_EDGES)),"f4");frame_broken_track=np.zeros((FRAMES,len(FRAME_EDGES)),"u1")
    impulse=np.asarray(base["contact_impulse"][:,0],float).copy();force=np.asarray(base["contact_force"][:,0],float).copy();point=np.asarray(base["contact_point"][:,0],float).copy();normal=np.asarray(base["contact_normal"][:,0],float).copy();kind=np.asarray(base["contact_kind"][:,0],"i1").copy()
    barrier=np.asarray(base["barrier_impulse"][:,0],float).copy();ground=np.asarray(base["body_ground_impulse"][:,0],float).copy();scrape=np.asarray(base["scrape_impulse"][:,0],float).copy();rb=None
    for frame in range(790,FRAMES):
      if rb is None:
        previous=789;yaw=math.atan2(rot[previous,1,0],rot[previous,0,0]);rb=CageBlack(pos[previous],vel[previous,:2],yaw,omega[previous,2],coupled,initial_plastic,initial_damage,phase[previous],break_feedback)
      rb.begin_frame()
      for substep in range(SUB):steer=rb.step((frame-1)/FPS+(substep+1)*DT)
      rb.update_breakage();pos[frame],rot[frame],vel[frame],omega[frame]=rb.origin(),rb.r,rb.v,rb.w;compression[frame],phase[frame]=rb.comp,rb.phase;steering[frame,:2]=steer
      cage[frame],plastic_track[frame],damage_track[frame]=rb.local_cage(),rb.plastic,rb.damage;broken_track[frame]=rb.broken
      frame_yield_track[frame],frame_broken_track[frame]=rb.frame_yield,rb.frame_broken
      impulse[frame],force[frame],point[frame],normal[frame],kind[frame]=rb.frame_impulse,rb.force,rb.point,rb.normal,rb.kind
      barrier[frame],ground[frame],scrape[frame]=rb.barrier_impulse,rb.ground_impulse,rb.scrape_impulse
    assert rb is not None
    return dict(pos=pos,rot=rot,vel=vel,omega=omega,compression=compression,phase=phase,steering=steering,cage=cage,plastic=plastic_track,damage=damage_track,broken=broken_track,frame_yield=frame_yield_track,frame_broken=frame_broken_track,impulse=impulse,force=force,point=point,normal=normal,kind=kind,barrier=barrier,ground=ground,scrape=scrape,rb=rb)

def sha256(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()
def main():
    OUT_DIR.mkdir(parents=True,exist_ok=True);base=np.load(V13_DIR/"motion.npz",allow_pickle=False);initial_plastic,initial_damage,pre_cage,pre_damage=precrush(base)
    coupled=simulate(True,base,initial_plastic,initial_damage);frozen=simulate(False,base,initial_plastic,initial_damage);unbroken=simulate(True,base,initial_plastic,initial_damage,False)
    for result in (coupled,frozen,unbroken):result["cage"][:790]=pre_cage;result["plastic"][:790]=pre_cage-REST;result["damage"][:790]=pre_damage
    payload={name:np.asarray(base[name]).copy() for name in base.files};payload["pos"][:,0]=coupled["pos"];payload["rot"][:,0]=coupled["rot"];payload["lin_vel"][:,0]=coupled["vel"];payload["ang_vel"][:,0]=coupled["omega"]
    payload["wheel_compression"][:,0]=coupled["compression"];payload["wheel_phase"][:,0]=coupled["phase"];payload["steering"][:,0]=coupled["steering"]
    payload["contact_impulse"][:,0]=coupled["impulse"];payload["contact_force"][:,0]=coupled["force"];payload["contact_point"][:,0]=coupled["point"];payload["contact_normal"][:,0]=coupled["normal"];payload["contact_kind"][:,0]=coupled["kind"]
    payload["barrier_impulse"][:,0]=coupled["barrier"];payload["barrier_force"][:,0]=coupled["barrier"]*FPS;payload["body_ground_impulse"][:,0]=coupled["ground"];payload["body_ground_force"][:,0]=coupled["ground"]*FPS;payload["scrape_impulse"][:,0]=coupled["scrape"];payload["scrape_force"][:,0]=coupled["scrape"]*FPS
    for frame in range(790,FRAMES):
      local=v13.RigidBlack.wheels.copy();local[:,2]+=coupled["compression"][frame];payload["wheel_centres"][frame,0]=coupled["pos"][frame]+local @ coupled["rot"][frame].T
    payload.update(cage_rest_local=REST.astype("f4"),cage_edges=EDGES,coupled_cage_local=coupled["cage"],cage_displacement_local=(coupled["cage"]-REST).astype("f4"),cage_plastic_local=coupled["plastic"],cage_damage=coupled["damage"],cage_edge_broken=coupled["broken"],frame_member_names=FRAME_MEMBER_NAMES,frame_member_edges=FRAME_EDGES,frame_member_yield=coupled["frame_yield"],frame_member_broken=coupled["frame_broken"])
    np.savez_compressed(OUT_DIR/"motion.npz",**payload);np.savez_compressed(OUT_DIR/"ablation.npz",fps=np.int32(FPS),time=np.arange(FRAMES,dtype="f4")/FPS,coupled_pos=coupled["pos"].astype("f4"),coupled_rot=coupled["rot"].astype("f4"),frozen_pos=frozen["pos"].astype("f4"),frozen_rot=frozen["rot"].astype("f4"),frozen_cage_local=frozen["cage"],frozen_edge_broken=frozen["broken"],unbroken_feedback_pos=unbroken["pos"].astype("f4"),unbroken_feedback_rot=unbroken["rot"].astype("f4"))
    position_delta=np.linalg.norm(coupled["pos"]-frozen["pos"],axis=1);relative=np.einsum("fji,fjk->fik",coupled["rot"],frozen["rot"]);angle_delta=np.degrees(np.arccos(np.clip((np.trace(relative,axis1=1,axis2=2)-1)/2,-1,1)));break_delta=np.linalg.norm(coupled["pos"]-unbroken["pos"],axis=1);break_relative=np.einsum("fji,fjk->fik",coupled["rot"],unbroken["rot"]);break_angle=np.degrees(np.arccos(np.clip((np.trace(break_relative,axis1=1,axis2=2)-1)/2,-1,1)));crb,frb=coupled["rb"],frozen["rb"]
    early=json.loads((V13_DIR/"events.json").read_text())["events"];events=[e for e in early if e["type"] in ("yellow_side","split")]
    for name,time_s in crb.first.items():
      if time_s is not None:events.append(dict(type=name,sample=round(time_s*FPS),time_s=round(time_s,6),vehicle="black"))
    if crb.first.get("ground_roof") is not None:
      time_s=crb.first["ground_roof"];events.append(dict(type="roof_impact",sample=round(time_s*FPS),time_s=round(time_s,6),vehicle="black"))
    speed=np.linalg.norm(coupled["vel"],axis=1);rest=np.flatnonzero((np.arange(FRAMES)/FPS>12)&(speed<.8))
    if len(rest):events.append(dict(type="rest",sample=int(rest[0]),time_s=round(rest[0]/FPS,6),vehicle="black"))
    events.sort(key=lambda event:event["sample"]);(OUT_DIR/"events.json").write_text(json.dumps(dict(schema="breakwater-events-v1",events=events),ensure_ascii=False,indent=2)+"\n")
    roll=np.degrees(np.unwrap(np.arctan2(coupled["rot"][:,2,0],coupled["rot"][:,2,2])))
    final_crush=coupled["plastic"][-1]
    upper_nodes=REST[:,2]>=1.47
    summary=dict(schema="keel15-coupled-body-in-white-v1",fps=FPS,frames=FRAMES,integration_hz=2400,events=events,frame_members=int(len(FRAME_EDGES)),coupled=dict(final_speed_mps=float(np.linalg.norm(coupled["vel"][-1])),maximum_roll_deg=float(np.max(np.abs(roll))),maximum_penetration_m=float(crb.max_penetration),broken_edges=int(crb.broken.sum()),broken_frame_members=int(crb.frame_broken.sum()),yielded_frame_members=int(np.count_nonzero(crb.frame_yield>.05)),maximum_plastic_m=float(np.linalg.norm(crb.plastic,axis=1).max()),upper_vertical_crush_m=float(-final_crush[upper_nodes,2].min()),upper_inward_crush_m=float(np.max(np.abs(final_crush[upper_nodes,0]))),final_position_m=np.asarray(coupled["pos"][-1]).tolist()),frozen_ablation=dict(final_speed_mps=float(np.linalg.norm(frozen["vel"][-1])),maximum_penetration_m=float(frb.max_penetration),max_position_delta_m=float(position_delta.max()),final_position_delta_m=float(position_delta[-1]),max_attitude_delta_deg=float(angle_delta.max())),broken_feedback_ablation=dict(max_position_delta_m=float(break_delta.max()),final_position_delta_m=float(break_delta[-1]),max_attitude_delta_deg=float(break_angle.max())))
    summary["motion_sha256"]=sha256(OUT_DIR/"motion.npz");(OUT_DIR/"summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n");(OUT_DIR/"road.json").write_bytes((V13_DIR/"road.json").read_bytes());print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":main()
