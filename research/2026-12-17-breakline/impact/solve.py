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
    groups={}
    def lot(key,interval):
        groups[key]=(interval,[])
        def piece(group,kind,p,dim,mass,paint):
            groups[key][1].append(dict(bay=group,kind=kind,p=p,dim=dim,mass=mass,paint=paint))
        return piece
    def drums(add,i,x,y):
        add(i,'drum',(x,y,.485),(.70,.70,.97),21,'vermilion')
    def fence(add,i,x,y,w=1.60):
        for s in (-1,1):
            add(i,'foot',(x+s*(w/2-.15),y,.065),(.22,.88,.13),9,'tyre')
            add(i,'rail',(x+s*(w/2-.15),y,.895),(.082,.096,1.51),3,'steel')
        add(i,'board',(x,y-.098,1.24),(w,.092,.51),5,'vermilion')
        add(i,'board',(x,y-.098,.51),(w,.092,.295),4,'vermilion')
        for s in (-1,1):add(i,'lamp',(x+s*(w/2-.15),y,1.752),(.185,.185,.185),.7,'amber')
    add=lot('divider',(8.2,14.5))
    fence(add,0,0.,170.32)
    for i in range(4):drums(add,i+1,(-1)**i*.32,171.68+1.22*i)
    add=lot('works',(21.4,29.8))
    for i in range(9):
        y=500.+3.1*i;x=-6.3-.07*i
        if i in (0,8):fence(add,i,x,y,1.45)
        else:
            add(i,'krail',(x,y,.445),(.77,2.16,.89),64,'ivory' if i%2==0 else 'vermilion')
            if i%2:add(i,'lamp',(x,y,.999),(.19,.193,.21),.65,'amber')
    add=lot('market',(32.5,36.2))
    for i in range(3):
        x=15.19+1.092*i
        for j in range(3):
            y=747.16+.988*j
            for a in range(3):
                add(3*i+j,'crate',(x,y,.20+.40*a),(.81,.86,.398),6.8,'pine' if (i+j+a)%2 else 'rust')
            for a in range(3):
                for b in range(3):
                    add(3*i+j,'ball',(x-.27+.27*a,y-.27+.27*b,1.33),(.245,)*3,1.3,'pumpkin' if (a+b)%3 else 'lime')
    add=lot('bypass',(45,50.7))
    for i in range(5):
        x=-11.18+i*1.679
        fence(add,i,x,1075.96)
    add=lot('gate',(49.15,56.8))
    x=1.29;y=1204.64
    for i in range(3):drums(add,100+i,x,1196.+2.35*i)
    for side in [-1,1]:
        for m in [-1,1]:
            add(0,'post',(x+side*.723,y+m*.892,1.447),(.111,.111,2.893),7.,'steel')
        for n in range(4):
            add(0,'flute',(x+side*.73,y,-.001+.136+n*.274),(.084,1.66,.271),3.7,'ocean')
        for j in range(3):
            for n in range(3):
                add(0,'pane',(x+side*.732,y+(j-1)*.546,1.328+n*.457),(.043,.541,.451),1.9,'window')
        for n in range(4):
            add(0,'flute',(x,y+side*.895,.137+n*.274),(1.324,.08,.269),3.2,'ocean')
        for j in range(3):
            for n in range(3):
                add(0,'pane',(x+(j-1)*.439,y+side*.894,1.329+n*.457),(.431,.044,.448),1.65,'window')
        add(0,'board',(x,y+side*.90,2.7),(1.32,.092,.409),4.,'vermilion')
        add(0,'rail',(x+side*.721,y,2.737),(.10,1.662,.302),4,'ivory')
    for i in range(4):add(0,'canopy',(x,y+(i-1.5)*.64,2.99),(1.98,.633,.148),6.1,'ocean')
    add(0,'lamp',(x,y,3.202),(.29,.29,.263),.92,'red')
    for i in range(3):drums(add,104+i,x+.18*i,1207.03+i*1.33)
    add=lot('verge',(52.45,59.2))
    for i in range(6):
        x=12.705;y=1293.7+1.20*i
        add(i,'beam',(x,y,1.42),(.147,.108,2.84),7.4,'steel')
        for j in range(4):add(i,'pane',(x,y+.596,.31+j*.626),(.052,1.062,.612),4.5,'window')
        add(i,'canopy',(x+.39,y+.52,2.91),(1.11,1.192,.132),7.9,'ocean')
    add=lot('median',(59.86,64))
    for i in range(6):
        x=-.12;y=1478.11+i*1.31
        drums(add,i,x,y)
    return groups

def vector(p):return ' '.join(map(str,p))
def proxy(j):
    if j==2:return '<geom type="box" pos="0 0 1.4" size="1.55 1.50 1.40" mass="4960" contype="2" conaffinity="1"/>'
    h=1.9 if j<2 else 1.60;w=1.05 if j<2 else .99
    return f'<geom type="box" pos="0 0 .584" size="{w} {2.56 if j<2 else 2.465} .375" mass="1670" contype="2" conaffinity="1"/><geom type="box" pos="0 0 {h*.73}" size="{w*.84} 1.54 {h*.26}" mass="460" contype="2" conaffinity="1"/>'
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
        parts.append(f'<body name="prop{i}" pos="{vector(b["p"])}"><freejoint/><geom type="{geom}" size="{vector(d)}" mass="{b["mass"]}"/></body>')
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
            for ix in indices[select]:
                if not locked[ix]:continue
                group=a[ix];matches=a==group;locked[matches]=False
                triggers.append(dict(t=round((f0+k/sub)/120,5),name=key,point=items[ix]['p'],count=int(matches.sum()),bay=int(group)))
        q[count:][locked]=home[locked]
        v[count:][locked]=0
        max_speed=max(max_speed,float(np.max(np.linalg.norm(v[count:,:3],axis=1))))
    awake=np.linalg.norm(result[-1,:,:3]-home[:,:3],axis=1)>.20
    assert np.isfinite(result).all()
    print(key,len(items),len(triggers),triggers[0]['t'] if triggers else None,awake.sum(),round(max_speed,2),round(result[:,:,2].max(),2),flush=True)
    return dict(start=f0,items=items,displaced=int(awake.sum()),peak_m_s=round(max_speed,2)),result,triggers
def main():
    src=Path(sys.argv[1]) if len(sys.argv)>1 else D.parent/'physics/state.npz'
    data=np.load(src);meta={};motion={};events=[]
    for k,(lim,items) in bays().items():
        meta[k],motion[k],hits=compute(k,lim,items,data['state']);events.extend(hits)
    np.savez_compressed(D/'debris.npz',**motion)
    for n,p in [('parts',meta),('events',events),('source',{'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'mujoco':mj.__version__})]:
        (D/(n+'.json')).write_text(json.dumps(p,indent=1)+'\n')
if __name__=='__main__':main()
