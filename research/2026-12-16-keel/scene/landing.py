"""Resolve detached trim with inertial tensors, gravity, Coulomb friction and contact torque."""
from pathlib import Path
import numpy as np, json,hashlib
from coachwork import TRIM
root=Path(__file__).resolve().parents[1]
ballast=[2.15,2.15,4.8,13.,3.9,1.38]
names=['headlamp-right','headlamp-left','bumper-end','running-board','roof-strip','mirror']
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def profile(j,a):
    return np.unique(TRIM[j].reshape(-1,3),axis=0) @ (.5*(a[[4,2,1]]-a[0]))
def produce():
    import mujoco as mj
    src=root/'structure/glass-120hz.npz'
    g=np.load(src);before=g['component_vertices_world'].astype(float)
    after=before.copy()
    release=g['component_release_frame']
    scale=12;hz=120*scale
    start=[];objects=[];initial=[];meshes=[]
    for j,a in enumerate(release):
        q=before[:,j];z=q[a:,:,2].min(1);k=max(a,a+np.flatnonzero(z<.004)[0]-4)
        start.append(k)
        pos=q[k].mean(0);v=(q[k+1].mean(0)-pos)*120.
        d=q[k]-pos;vv=(q[k+1]-q[k])*120.-v
        # Least-squares angular speed from all eight tracked material points.
        inertia=(d*d).sum()*np.eye(3)-d.T@d
        omega=np.linalg.solve(inertia,np.cross(d,vv).sum(0))
        verts=profile(j,q[k])
        assert pos[1] < 100 or pos[1]>240
        points=' '.join(f'{x:.8f}'for x in verts.flat)
        meshes.append(f'<mesh name="a{j}" vertex="{points}"/>')
        initial.append((pos,d,v,omega))
        objects.append(f'<body name="piece{j}" pos="{j*4} -300 10"><freejoint/><geom type="mesh" mesh="a{j}" mass="{ballast[j]}" friction=".81 .022 .005" solref=".0039 .73" solimp=".95 .99 .001"/></body>')
    # Finite main deck, matching the left rail built in harbour.py. The right
    # fork is outside these trajectories; its surveyed approach starts at y=172.
    shore=[]
    def box(title,x,y,z,w,l,h):
        shore.append(f'<geom name="{title}" type="box" pos="{x} {y} {z}" size="{w/2} {l/2} {h/2}" friction=".76 .016 .003" solref=".004 .71"/>')
    left,right=-8.24,4.57
    box("deck",(left+right)/2,200,-.32,right-left,600,.64)
    for i,(z,w,h) in enumerate([(-.1,.41,.5),(.25,.116,.099),(.442,.091,.113),(.794,.139,.119)]):
        box(f"rail{i}",left,200,z,w,600,h)
    for i in range(80):
        box(f"post{i}",left,i*4,.38,.117,.165,.87)
        box(f"base{i}",left,i*4,.173,.275,.267,.252)
    xml=f'''<mujoco><compiler inertiafromgeom="true"/><option timestep="{1/hz}" gravity="0 0 -9.81" cone="elliptic" iterations="32" integrator="implicitfast"/>
    <asset>{''.join(meshes)}</asset><worldbody>{''.join(shore)}{''.join(objects)}</worldbody></mujoco>'''
    model=mj.MjModel.from_xml_string(xml)
    data=mj.MjData(model)
    first=[None]*6;contacts=[0]*6;rail=[None]*6;rail_hits=[0]*6
    for frame in range(min(start),len(after)):
        for j,k in enumerate(start):
            if frame==k:
                p,d,vel,w=initial[j]
                data.qpos[j*7:j*7+7]=[*p,1,0,0,0]
                data.qvel[j*6:j*6+6]=[*vel,*w]
        for step in range(scale):
            # Keep unspawned bodies far from the roadway at their pre-release positions.
            for j,k in enumerate(start):
                if frame<k:
                    data.qpos[j*7+2]=10.;data.qvel[j*6:j*6+6]=0.
            mj.mj_step(model,data)
            for hit in data.contact:
                for geom,other in (hit.geom,hit.geom[::-1]):
                    j=model.geom_bodyid[geom]-1
                    if j>=0 and frame>=start[j]:
                        if first[j] is None:first[j]=frame+step/scale
                        contacts[j]+=1
                        if 0<other<len(shore):
                            if rail[j] is None:rail[j]=frame+step/scale
                            rail_hits[j]+=1
            if step==0:
                for j,k in enumerate(start):
                    if frame<k:continue
                    r=data.xmat[j+1].reshape(3,3)
                    p=data.xpos[j+1]
                    after[frame,j]=initial[j][1] @ r.T+p
    stats=[]
    for j,k in enumerate(start):
        q=after[k:,j];unit=np.unique(TRIM[j].reshape(-1,3),axis=0)
        def heights(q):
            return .5*np.einsum('ij,kj->ik',q[:,[4,2,1],2]-q[:,0:1,2],unit)+q[:,:,2].mean(1,keepdims=True)
        # No lateral clamps or off-deck road projection. Reject a new path
        # that leaves the measured strip instead of manufacturing support.
        edges=.5*np.einsum('ij,kj->ik',q[:,[4,2,1],0]-q[:,0:1,0],unit)+q[:,:,0].mean(1,keepdims=True)
        lo=float(edges.min());hi=float(edges.max())
        print(names[j],lo,hi,rail[j],rail_hits[j],flush=True)
        assert lo>left and hi<right and q[:,:,1].min()>-100 and q[:,:,1].max()<320
        low=heights(q).min(1)
        assert abs(q[0]-before[k,j]).max()<1e-6
        # Resolve only the solver's small contact tolerance for the render mesh.
        after[k:,j,:,2]+=np.maximum(.0006-low,0.)[:,None]
        h=heights(after[k:,j]);old=heights(before[k:,j])
        stats.append(dict(part=names[j],mass_assumption_kg=ballast[j],spawn=int(k),first_mujoco_contact=first[j],
            contact_substeps=contacts[j],first_rail_contact=rail[j],rail_contacts=rail_hits[j],min_mesh_x=lo,max_mesh_x=hi,peak_correction_mm=round(1000*max(.0,.0006-low.min()),4),
            old_final_height_m=float(old[-1].max()),new_final_height_m=float(h[-1].max()),
            final_speed_m_s=float(np.linalg.norm(np.diff(after[-2:,j].mean(1),axis=0))*120),
            old_height_at_1440=float(old[1440-k].max()),new_height_at_1440=float(h[1440-k].max())))
    assert all(rail[j] is not None for j in (0,1,2))
    assert stats[3]['new_final_height_m']<.14
    assert stats[3]['new_height_at_1440']<.2
    print([(x['part'],x['spawn'],round(x['new_height_at_1440'],3),round(x['new_final_height_m'],3),x['peak_correction_mm'],round(x['final_speed_m_s'],3))for x in stats])
    out=root/'scene/landing.npz'
    np.savez_compressed(out,vertices=after.astype('f'),spawn=np.array(start))
    (root/'evidence/landing.json').write_text(json.dumps(dict(mujoco=mj.__version__,input_sha256=sha(src),output_sha256=sha(out),
        hz=hz,render_hz=120,stats=stats,scope='Free parts against deck and each other. Release, ramp flight and car tracks unchanged. No feedback to vehicles.'),indent=2)+'\n')
if __name__=='__main__':produce()
