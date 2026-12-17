#!/usr/bin/env python3
"""Validate V15 coupled BIW physics, continuity and counterfactuals."""
from __future__ import annotations
import json,os
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];DATA=Path(os.environ.get("BREAKWATER_PHYSICS_OUTPUT_DIR",HERE));F=2150
def main():
    d=np.load(DATA/"motion.npz",allow_pickle=False);a=np.load(DATA/"ablation.npz",allow_pickle=False);s=json.loads((DATA/"summary.json").read_text())
    shapes={"pos":(F,3,3),"rot":(F,3,3,3),"wheel_centres":(F,3,4,3),"coupled_cage_local":(F,225,3),"cage_displacement_local":(F,225,3),"cage_plastic_local":(F,225,3),"cage_damage":(F,225),"cage_edge_broken":(F,560),"contact_impulse":(F,3,3),"frame_member_yield":(F,94),"frame_member_broken":(F,94)}
    for key,shape in shapes.items():
      assert d[key].shape==shape,(key,d[key].shape);assert np.all(np.isfinite(d[key])),key
    assert d["vehicle_names"].tolist()==["black","yellow","blue"]
    assert np.max(np.abs(d["coupled_cage_local"]-(d["cage_rest_local"]+d["cage_displacement_local"])))<2e-6
    assert np.all(np.diff(d["cage_damage"],axis=0)>=-1e-7)
    assert np.all(np.diff(d["cage_edge_broken"].astype(int),axis=0)>=0)
    assert d["frame_member_names"].shape==(94,) and d["frame_member_edges"].shape==(94,2)
    assert np.all(np.diff(d["frame_member_yield"],axis=0)>=-1e-7)
    assert np.all(np.diff(d["frame_member_broken"].astype(int),axis=0)>=0)
    assert np.max(np.abs(d["wheel_phase"][790,0]-d["wheel_phase"][789,0]))<1.0
    R=d["rot"][:,0].astype(float);identity=np.einsum("fji,fjk->fik",R,R)
    assert np.max(np.abs(identity-np.eye(3)))<2e-5;assert np.min(np.linalg.det(R))>.99998
    roll=np.degrees(np.unwrap(np.arctan2(R[:,2,0],R[:,2,2])));speed=np.linalg.norm(d["lin_vel"][:,0],axis=1)
    assert 170<np.max(np.abs(roll))<230;assert R[-1,2,2]<-.968;assert abs(R[-1,2,0])<.05 and abs(R[-1,2,1])<.10;assert speed[-1]<.05
    # V14 ended near y=289.6 m.  The added distributed roof/rail contact must
    # stop the inverted shell without moving the scene to a new camera block.
    assert 280<d["pos"][-1,0,1]<300
    assert s["coupled"]["maximum_penetration_m"]<=.018001
    assert s["coupled"]["broken_edges"]>0 and s["coupled"]["maximum_plastic_m"]>.05
    assert s["coupled"]["yielded_frame_members"]>=6
    assert .15<s["coupled"]["upper_vertical_crush_m"]<.26
    assert .03<s["coupled"]["upper_inward_crush_m"]<.16
    delta=np.linalg.norm(a["coupled_pos"]-a["frozen_pos"],axis=1)
    assert delta.max()>.25 and s["frozen_ablation"]["max_attitude_delta_deg"]>5
    break_delta=np.linalg.norm(a["coupled_pos"]-a["unbroken_feedback_pos"],axis=1)
    # This run has yielded but not snapped explicit frame members; lattice-edge
    # break feedback is therefore expected to be smaller than the frozen-cage
    # counterfactual, but it still needs a measurable trajectory effect.
    assert break_delta.max()>.005 and s["broken_feedback_ablation"]["max_position_delta_m"]>.005
    mesh=np.load(ROOT/"research/2026-12-16-breakwater/asset/outputs/black-suv/render-mesh.npz");points=np.unique(mesh["position"][mesh["position"][:,2]>1.30],axis=0)
    unit=np.clip((points-[-.96,-2.22,.28])/[1.92,4.44,1.60],0,1)*[4,8,4];lower=np.minimum(unit.astype(int),[3,7,3]);fraction=unit-lower;corner=np.indices((2,2,2)).reshape(3,8).T
    indices=(lower[:,None,:]+corner) @ np.array([1,5,45]);weights=np.prod(np.where(corner,fraction[:,None,:],1-fraction[:,None,:]),axis=2);clearance=[]
    for frame in range(1210,F):
      projection=d["cage_displacement_local"][frame] @ R[frame,2];depth=points @ R[frame,2]+np.sum(projection[indices]*weights,axis=1)+d["pos"][frame,0,2];clearance.append((frame,float(depth.min()),int((depth<0).sum())))
    clearance=np.asarray(clearance);np.savetxt(DATA/"contact.csv",clearance,delimiter=",",header="sample,minimum_before_residual_m,vertices_before_residual_below_zero",comments="",fmt="%d,%.6f,%d")
    assert clearance[:,1].min()>=-.04
    events={e["type"]:e for e in json.loads((DATA/"events.json").read_text())["events"]}
    assert events["barrier_left_front"]["sample"]<events["ground_side"]["sample"]<events["roof_impact"]["sample"]<events["rest"]["sample"]
    result=dict(status="pass",roll_deg=float(np.max(np.abs(roll))),final_speed_mps=float(speed[-1]),final_position_m=d["pos"][-1,0].astype(float).tolist(),final_up=R[-1,2].tolist(),minimum_visible_roof_m=float(clearance[:,1].min()),broken_edges=int(d["cage_edge_broken"][-1].sum()),yielded_frame_members=int(np.count_nonzero(d["frame_member_yield"][-1]>.05)),vertical_roof_crush_m=float(s["coupled"]["upper_vertical_crush_m"]),inward_aperture_crush_m=float(s["coupled"]["upper_inward_crush_m"]),ablation_max_delta_m=float(delta.max()),broken_feedback_delta_m=float(break_delta.max()))
    (DATA/"validation.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n");print(json.dumps(result))
if __name__=="__main__":main()
