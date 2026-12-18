"""Frangible street furniture. Replay the primary bodies in a secondary MuJoCo island.
The pose, quaternion and velocities of every vehicle are sampled on the main clock.
Each bay is attached until the first outside contact. No scripted fragment launches.
"""
from pathlib import Path
from collections import defaultdict
import sys,json,math,hashlib
import numpy as np
import mujoco as mj
from scipy.spatial.transform import Rotation
D=Path(__file__).resolve().parent
Hz=120
def bays():
    """Street furniture grouped by physical breakaway mount.

    Each bay unlocks only after a vehicle or already-released part reaches it.
    The intervals deliberately overlap the junctions.  This keeps every piece
    on the primary 120 Hz clock while allowing the exact vehicle timing to
    change during the coupled-rig search.
    """
    groups={}
    def lot(key,interval):
        groups[key]=(interval,[])
        def piece(group,kind,p,dim,mass,paint,yaw=0.0):
            # Tempered street glazing is represented by several independently
            # colliding tiles.  A released kiosk wall therefore disintegrates
            # instead of travelling as one implausibly rigid rectangle.
            if kind=='pane' and dim[2]>.47:
                cols=3;rows=4;horizontal=dim[0] if dim[0]>dim[1] else dim[1]
                local_axis=np.array((math.cos(yaw),math.sin(yaw))) if dim[0]>dim[1] else np.array((-math.sin(yaw),math.cos(yaw)))
                for col in range(cols):
                    for row in range(rows):
                        offset=(col-(cols-1)/2)*horizontal/cols*local_axis
                        point=(p[0]+offset[0],p[1]+offset[1],p[2]+(row-(rows-1)/2)*dim[2]/rows)
                        subdim=(dim[0]/cols,dim[1],dim[2]/rows) if dim[0]>dim[1] else (dim[0],dim[1]/cols,dim[2]/rows)
                        groups[key][1].append(dict(bay=group,kind=kind,p=point,dim=subdim,
                            mass=mass/(cols*rows),paint=paint,yaw=yaw))
                return
            groups[key][1].append(dict(bay=group,kind=kind,p=p,dim=dim,mass=mass,paint=paint,yaw=yaw))
        return piece
    def drums(add,i,x,y,yaw=0.0):
        add(i,'drum',(x,y,.485),(.70,.70,.97),21,'vermilion',yaw)
    def fence(add,i,x,y,w=1.60,yaw=0.0):
        for s in (-1,1):
            # Offsets are rotated with the fixture so an east-west barricade
            # remains a single physical assembly.
            ox=s*(w/2-.15)*math.cos(yaw);oy=s*(w/2-.15)*math.sin(yaw)
            add(i,'foot',(x+ox,y+oy,.065),(.22,.88,.13),9,'tyre',yaw)
            add(i,'rail',(x+ox,y+oy,.895),(.082,.096,1.51),3,'steel',yaw)
        add(i,'board',(x,y,1.24),(w,.092,.51),5,'vermilion',yaw)
        add(i,'board',(x,y,.51),(w,.092,.295),4,'vermilion',yaw)
        for s in (-1,1):
            ox=s*(w/2-.15)*math.cos(yaw);oy=s*(w/2-.15)*math.sin(yaw)
            add(i,'lamp',(x+ox,y+oy,1.752),(.185,.185,.185),.7,'amber',yaw)

    # The first corridor is deliberately cluttered, forcing the tow cars to
    # open their formation before the first turn.
    add=lot('north_split',(6.0,19.0))
    for i,x in enumerate((-3.7,-1.2,1.2,3.7)):
        fence(add,i,x,149.7,1.45)
        drums(add,20+i,x,152.0+(i&1)*1.2)

    # Outer pavement at the first right turn.  Separate bays let a clipped
    # awning collapse into its neighbour instead of launching the whole block.
    add=lot('first_corner',(13.0,33.0))
    for i in range(5):
        # North pavement of the eastbound exit.  A heavily loaded vault runs
        # wide here even when both tow cars clear the tangent.
        x=8.0+i*4.9;y=299.65+math.sin(i)*.08
        add(i,'post',(x,y,1.39),(.13,.13,2.78),9.2,'steel')
        add(i,'pane',(x+.48,y,1.13),(.94,.046,1.68),5.2,'window')
        add(i,'canopy',(x+.34,y,2.74),(1.28,1.15,.14),11.5,'ocean')
    for i in range(7):drums(add,40+i,5.8+i*4.15,301.85)

    # Cross-street police enter through this temporary market.  Fruit, crates
    # and stall frames are independent masses after a vehicle opens each bay.
    add=lot('cross_market',(20.0,43.0))
    for i in range(4):
        x=166.8+i*1.18;y=305.6+(i&1)*1.02
        for a in range(3):
            add(i,'crate',(x,y,.20+.40*a),(.84,.86,.398),7.1,'pine' if (i+a)%2 else 'rust',math.pi/2)
        for a in range(3):
            for b in range(3):add(i,'ball',(x-.27+.27*a,y-.27+.27*b,1.40),(.245,)*3,1.3,'pumpkin' if (a+b+i)%3 else 'lime')
        add(i,'post',(x-1.0,y,1.45),(.10,.10,2.90),7.8,'steel')
        add(i,'post',(x+1.0,y,1.45),(.10,.10,2.90),7.8,'steel')
        add(i,'canopy',(x,y,2.94),(2.12,1.55,.16),16.0,'ivory')

    # A row of construction barriers narrows the northbound leg after the
    # second corner, giving side-street interceptors something to scatter.
    add=lot('second_turn',(29.0,51.0))
    for i in range(8):
        y=312.0+i*2.52;x=341.2+math.sin(i)*.22
        if i in (0,7):fence(add,i,x,y,1.55,math.pi/2)
        else:
            add(i,'krail',(x,y,.445),(2.16,.77,.89),68,'ivory' if i%2==0 else 'vermilion',math.pi/2)
            if i%2:add(i,'lamp',(x,y,.999),(.19,.193,.21),.65,'amber')

    # Final corner.  Its kiosk, glazing and canopy sit just beyond the outer
    # kerb of the towing turn.  The vault and struck police cars can propagate
    # the event into the complete assembly.
    add=lot('sweep_kiosk',(48.,64.))
    # A small traffic-control kiosk on the corner island sits in the vault's
    # outward sweep.  It is clear of the two interceptor staging positions.
    x=330.0;y=638.1
    for side in (-1,1):
        for m in (-1,1):add(0,'post',(x+side*.82,y+m*1.12,1.54),(.13,.13,3.08),9.0,'steel')
        for j in range(4):
            add(0,'pane',(x+side*.83,y+(j-1.5)*.55,1.42),(.044,.53,2.10),2.7,'window')
    for j in range(4):add(0,'pane',(x+(j-1.5)*.55,y+1.13,1.42),(.53,.044,2.10),2.7,'window')
    for j in range(5):add(0,'canopy',(x+(j-2)*.52,y,3.17),(.55,2.55,.17),8.2,'ocean')
    add(0,'board',(x,y+1.18,2.74),(1.78,.10,.48),5.5,'vermilion')
    for i in range(8):drums(add,30+i,347.6+(i%4)*.96,649.45+(i%4)*.43+(i//4)*.99)

    # The north leg gets a side-street shelter and newspaper racks.  Crossing
    # police propagate the roadblock failure through this installation.
    add=lot('north_cross',(38.,57.))
    for i in range(7):
        x=327.2 if i<4 else 352.8;y=478.+2.4*(i%4)
        add(i,'beam',(x,y,1.44),(.14,.11,2.88),7.4,'steel',math.pi/2)
        for j in range(3):add(i,'pane',(x+.56,y,.38+j*.73),(1.06,.052,.70),4.5,'window',math.pi/2)
        add(i,'canopy',(x+.52,y+.37,3.0),(1.18,1.13,.14),8.1,'ocean',math.pi/2)
    for i in range(5):
        add(20+i,'crate',(347.8+i*.95,467.1,.32),(.77,.68,.64),9.2,'rust',math.pi/2)
    add=lot('channel_markers',(50.0,57.5))
    for j in range(6):
        y=578.+j*2.07
        add(j,'rail',(340.,y,.365),(.095,.095,.73),1.3,'vermilion')
        add(j,'foot',(340.,y,.042),(.48,.58,.084),4.0,'tyre')
        add(j,'board',(340.,y,.56),(.136,.136,.115),.15,'ivory')
    return groups

def vector(p):return ' '.join(map(str,p))
def proxy(j):
    if j<2:
        return ('<geom type="box" size="1.02 1.83 .42" pos="0 -.83 .62" mass="1390" friction=".2 .002 .0004" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="box" size=".89 1.16 .44" pos="0 -.33 1.49" mass="590" friction=".14 .002 .0004" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="box" size=".89 .14 .54" pos="0 1.09 1.48" quat=".953717 .300706 0 0" mass="190" friction=".09 .001 .0003" priority="3" contype="2" conaffinity="1"/>'
        '<geom type="ellipsoid" size="1.14 1.47 .54" pos="0 1.405 .727" mass="780" friction=".16 .002 .0004" priority="3" contype="2" conaffinity="1"/>')

    if j==2:return '<geom type="box" priority="2" friction=".21 .003 .0009" pos="0 0 1.4" size="1.55 1.50 1.40" mass="4960" contype="2" conaffinity="1"/>'
    h=2.03 if j<2 else 1.60;w=1.085 if j<2 else .99
    return f'<geom type="box" priority="2" friction=".16 .003 .0008" pos="0 0 .584" size="{w} {2.85 if j<2 else 2.465} .375" mass="1670" contype="2" conaffinity="1"/><geom type="box" priority="2" friction=".14 .002 .0005" pos="0 0 {h*.73}" size="{w*.84} 1.54 {h*.26}" mass="460" contype="2" conaffinity="1"/>'
def compute(key,interval,items,state):
    f0,f1=[round(t*Hz) for t in interval]
    n=len(items);used=[j for j in range(13) if np.min(abs(state[f0:f1+1,j,1]-items[0]['p'][1]))<52.]
    sub=10 if key=='gate' else 4
    parts=[f'<mujoco><option timestep="{1/(120*sub)}" cone="elliptic" iterations="13" tolerance="1e-7" integrator="implicitfast"/><default><geom solref=".008 0.83" solimp=".94 .99 .0008" friction=".52 .006 .001"/></default><worldbody><geom type="plane" size="0 0 .01" conaffinity="1" contype="0"/>']
    for j in used:parts.append(f'<body name="rig{j}"><freejoint/>'+proxy(j)+'</body>')
    for i,b in enumerate(items):
        geom='sphere' if b['kind'] in ('ball','lamp') else 'cylinder' if b['kind']=='drum' else 'box'
        size=np.array(b['dim'])*.498
        d={'sphere':size[:1],'cylinder':size[[0,2]],'box':size}[geom]
        quat=(math.cos(b.get('yaw',0.0)/2),0,0,math.sin(b.get('yaw',0.0)/2))
        parts.append(f'<body name="prop{i}" pos="{vector(b["p"])}" quat="{vector(quat)}"><freejoint/><geom type="{geom}" size="{vector(d)}" mass="{b["mass"]}"/></body>')
    model=mj.MjModel.from_xml_string(''.join(parts)+'</worldbody></mujoco>')
    data=mj.MjData(model);count=len(used);propstart=count+1
    q=data.qpos.reshape(-1,7);v=data.qvel.reshape(-1,6);home=q[count:].copy()
    result=np.empty((f1-f0+1,n,7),dtype=np.float32)
    locked=np.ones(n,dtype=bool);a=np.array([b['bay'] for b in items])
    triggers=[];max_speed=0.
    # Interpolate states in SE(3) so velocities in the contact set include roll.
    m=state[f0:f1+1,used];r=Rotation.from_euler('xyz',m[:,:,[4,5,3]].reshape(-1,3))
    ori=r.as_quat().reshape(len(m),count,4)
    for i in range(1,len(m)):ori[i,np.sum(ori[i]*ori[i-1],axis=1)<0]*=-1
    qr=np.concatenate([m[:,:,:3],ori[:,:,[3,0,1,2]]],axis=-1)
    cross=np.array([np.prod(sorted(b['dim'])[1:]) for b in items])
    drag=np.clip(.78*cross/np.array([b['mass'] for b in items]),.01,.9)
    for k in range((f1-f0)*sub+1):
        h=k//sub
        if k%sub==0:result[h]=q[count:]
        if h==f1-f0:break
        q[:count]=qr[h]*(1-(k%sub)/sub)+qr[h+1]*((k%sub)/sub)
        q[:count,3:]/=np.linalg.norm(q[:count,3:],axis=1)[:,None]
        for i in range(count):
            v[i,:3]=(qr[h+1,i,:3]-qr[h,i,:3])*120.
            mj.mju_subQuat(v[i,3:],qr[h+1,i,3:],qr[h,i,3:]);v[i,3:]*=120.
        v[count:,:3]/=1.+(np.linalg.norm(v[count:,:3],axis=1)*drag/(120*sub))[:,None]
        v[count:,3:]/=1.+(np.linalg.norm(v[count:,3:],axis=1)*.032/(120*sub))[:,None]
        mj.mj_step(model,data)
        g=model.geom_bodyid[data.contact.geom]
        for aa,bb in ((g[:,0],g[:,1]),(g[:,1],g[:,0])):
            sel=(aa>=propstart)&(bb>0)
            indices=aa[sel]-propstart;other=bb[sel]-propstart
            select=locked[indices]&((other<0)|~locked[np.maximum(0,other)])
            for ix,other_body in zip(indices[select],bb[sel][select]):
                if not locked[ix]:continue
                group=a[ix];matches=a==group;locked[matches]=False
                other_body=int(other_body)
                relative=float(np.linalg.norm(v[other_body-1,:3]-v[count+ix,:3])) if other_body>0 else 0.0
                kind=items[ix]['kind']
                material=('glass' if kind=='pane' else 'metal' if kind in
                    ('post','rail','beam','canopy','flute') else 'concrete' if kind=='krail' else 'street-prop')
                triggers.append(dict(t=round((f0+k/sub)/120,5),end=round(interval[1],5),
                    name=key,material=material,point=items[ix]['p'],count=int(matches.sum()),
                    bay=int(group),impulse=round(items[ix]['mass']*relative,3)))
        q[count:][locked]=home[locked]
        v[count:][locked]=0
        max_speed=max(max_speed,float(np.max(np.linalg.norm(v[count:,:3],axis=1))))
    awake=np.linalg.norm(result[-1,:,:3]-home[:,:3],axis=1)>.20
    assert np.isfinite(result).all()
    print(key,len(items),len(triggers),triggers[0]['t'] if triggers else None,awake.sum(),round(max_speed,2),round(result[:,:,2].max(),2),flush=True)
    return dict(start=f0,end=f1,items=items,displaced=int(awake.sum()),peak_m_s=round(max_speed,2)),result,triggers
def main():
    src=Path(sys.argv[1]) if len(sys.argv)>1 else D.parent/'physics/state.npz'
    data=np.load(src);meta={};motion={};events=[]
    for k,(lim,items) in bays().items():
        meta[k],motion[k],hits=compute(k,lim,items,data['state']);events.extend(hits)
    np.savez_compressed(D/'debris.npz',**motion)
    for n,p in [('parts',meta),('events',events),('source',{'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'mujoco':mj.__version__})]:
        (D/(n+'.json')).write_text(json.dumps(p,indent=1)+'\n')
if __name__=='__main__':main()
