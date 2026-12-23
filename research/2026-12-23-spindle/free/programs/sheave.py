"""SI, Z up, X across road, Y forward. MuJoCo free car, vault, two planar tractors.
One-way spring rest travel at component level, not a continuum model."""
from pathlib import Path
import numpy as np, mujoco as mj, csv, sys, json
D=Path(__file__).resolve().parents[1]
E=D/'evidence'
def scene(vx=3.8):
    xml="""<mujoco model="spindle"><compiler angle="radian"/><option timestep="0.0006944444444444445" integrator="implicitfast" iterations="40" cone="elliptic" gravity="0 0 -9.81"/>
    <default><geom solref=".005 1" solimp=".95 .99 .001" friction=".08 .01 .001"/></default>
    <worldbody><geom name="road" type="plane" size="100 100 .1" friction=".025 .001 .0001"/>
    <geom name="kerb" type="box" pos="5.93 13.4 .135" size=".15 5 .135" friction=".12 .01 .001"/>
    <body name="police" pos="4.6 0 .76"><freejoint name="car"/>
    <inertial pos="0 0 0" mass="1580" diaginertia="3180 728 3420"/>
    <geom name="pan" type="box" pos=".065 0 -.118" size=".80 2.22 .24" friction=".43 .02 .002"/>
    <geom name="runner" type="capsule" fromto=".87 -1.64 .095 .87 1.64 .095" size=".102" friction=".25 .01 .001"/>
    """
    for j,(x,y) in enumerate([(-.58,-1.43),(.78,-1.43),(-.58,1.43),(.78,1.43)]):
        xml+=f'<geom name="tyre{j}" type="sphere" pos="{x} {y} -.449" size=".31" friction=".026 .002 .0001"/>'
    xml+='''<body name="door" pos="-1.002 0 .100"><joint name="skin" type="slide" axis="1 0 0" solreflimit=".0035 1" range="0 .252" damping="4000"/>
    <geom name="old" type="box" size=".062 1.38 .27" mass="56" friction=".15 .002 .001" contype="2" conaffinity="4"/></body>'''
    for j,(x,y) in enumerate([(-.62,-.90),(.62,-.90),(-.62,.86),(.62,.86)]):
        xml+=f'''<body name="post{j}" pos="{x} {y} .646"><joint name="post{j}" type="slide" axis="0 0 -1" damping="2100" range="0 .265"/>
        <geom name="rail{j}" type="capsule" fromto="0 -.26 0 0 .26 0" size=".086" mass="31" friction=".49 .008 .002"/></body>'''
    xml+='''</body><body name="vault" pos=".33 .2 1.151"><freejoint name="box"/>
    <geom name="steel" type="box" size="1.32 1.1 1.15" mass="4400" friction=".109 .004 .0005" contype="5" conaffinity="3"/></body>'''
    for j,x in enumerate([-1.6,3.9]):
        xml+=f'''<body name="tow{j}" pos="{x} 11 .81"><joint name="lane{j}" type="slide" axis="1 0 0"/>
        <joint name="drive{j}" type="slide" axis="0 1 0"/>
        <geom name="truck{j}" type="box" size=".93 2.12 .72" mass="2420"/></body>'''
    return xml+'</worldbody></mujoco>'
def run(pulse=0.,vx=3.8,mu=.49,soft=1.,save=False,reinforce=1.):
    xml=scene().replace('friction=".49 ',f'friction="{mu} ')
    m=mj.MjModel.from_xml_string(xml);d=mj.MjData(m)
    def body(n):return m.body(n).id
    def geo(n):return m.geom(n).id
    def dof(n):return m.joint(n).dofadr[0]
    def addr(n):return m.joint(n).qposadr[0]
    joints=['skin']+['post'+str(i) for i in range(4)]
    jd=np.array(list(map(dof,joints)));ja=np.array(list(map(addr,joints)))
    steel=geo('steel');old=geo('old');road=geo('road');kerb=geo('kerb')
    rail={geo('rail'+str(i)):i for i in range(4)}
    police=body('police');vault=body('vault');tow=[body('tow0'),body('tow1')]
    car=dof('car');box=dof('box')
    d.qvel[car+1]=17.4;d.qvel[box:box+2]=[vx,17.9]
    for j in range(2):d.qvel[dof('drive'+str(j))]=18.5
    mj.mj_forward(m,d)
    k=np.array([.79,1.22,1.09,1.26,1.10])*1e6*soft
    yield0=np.array([26,15,13,16,14])*1000*soft
    hard=np.array([125,82,80,87,86])*1000*soft
    k[0]*=reinforce;yield0[0]*=reinforce;hard[0]*=reinforce
    rest=np.zeros(5);work=0.;out=[];patches=[];events=[];cf=np.zeros(6);trip=None
    axes=np.array([[-.85,1.03,-.52],[.85,1.03,-.52]])
    slack=np.zeros(2);last=np.zeros(2);lengths=np.zeros(2);T=np.zeros(2)
    for tick in range(480):
        totals=np.zeros(6);pts=np.zeros((4,3));peak=np.zeros(4)
        for sub in range(12):
            step=12*tick+sub
            t=step/1440.
            d.qfrc_applied[:]=0;d.xfrc_applied[:]=0
            # Each rope only pulls. Both endpoints receive the same tension.
            for j,b in enumerate(tow):
                A=d.xpos[vault]+d.xmat[vault].reshape(3,3)@axes[j]
                B=d.xpos[b]+[0,-2.,-.15]
                delta=B-A;L=np.linalg.norm(delta);rate=(L-last[j])*1440 if step else 0.
                if step==0:slack[j]=9.20
                last[j]=L;lengths[j]=L
                T[j]=np.clip(1250000*(L-slack[j])+11000*rate,0,105000) if L>slack[j] else 0.
                f=delta*(T[j]/L)
                d.xfrc_applied[vault,:3]+=f;d.xfrc_applied[vault,3:]+=np.cross(A-d.xpos[vault],f)
                d.xfrc_applied[b,:3]-=f
                ix=dof('lane'+str(j));iy=ix+1
                d.qfrc_applied[ix]=np.clip((-d.qvel[ix]*3900-d.qpos[addr('lane'+str(j))]*3300),-8000,8000)
                d.qfrc_applied[iy]=np.clip(5200*(20.1-d.qvel[iy]),0,13500)
            if trip is not None and 0<t-trip<.205:
                d.xfrc_applied[police,4]=pulse*np.sin(np.pi*(t-trip)/.205)
            d.qfrc_applied[jd]=-k*(d.qpos[ja]-rest)
            mj.mj_step(m,d)
            gate=np.zeros(5,dtype=bool)
            for h in range(d.ncon):
                con=d.contact[h];g1,g2=map(int,con.geom)
                if g1==old or g2==old:
                    if steel not in (g1,g2):continue
                    ix=4;gate[0]=True
                elif kerb in (g1,g2):
                    if steel in (g1,g2):continue
                    ix=5
                elif road in (g1,g2) and (g1 in rail or g2 in rail):
                    ix=rail.get(g1,rail.get(g2));gate[ix+1]=True
                else:continue
                mj.mj_contactForce(m,d,h,cf)
                normal=max(cf[0],0.)
                if ix==5 and normal>1500 and trip is None:trip=t
                totals[ix]+=normal/12
                if ix<4:
                    pts[ix]+=con.pos*normal/12
                    peak[ix]=max(peak[ix],normal)
            # Only the material being loaded can acquire permanent strain.
            new=np.clip((k*(d.qpos[ja]-rest)-yield0-hard*rest)/(k+hard),0,.24-rest)*gate
            work+=np.dot(new,yield0+hard*(rest+new*.5));rest+=new
            if save and (gate.any() or new.any()):events.append([step,*gate.astype(int),*new])
        for j in range(4):
            point=pts[j]/totals[j] if totals[j]>0 else [0.,0.,0.]
            patches.append([tick,j,totals[j],peak[j],*point])
        q=d.qpos[addr('car'):addr('car')+7];b=d.qpos[addr('box'):addr('box')+7]
        angle=np.arctan2(d.xmat[police,2],d.xmat[police,8])
        out.append([tick,*q,*d.qvel[car:car+6],angle,*b,*d.qvel[box:box+3],*d.xpos[tow,:2].flatten(),*lengths,*T,*rest,*d.qpos[ja],*totals,work])
    names='tick x y z qw qx qy qz vx vy vz wx wy wz roll bx by bz bw bi bj bk bvx bvy bvz tx0 ty0 tx1 ty1 len0 len1 force0 force1 door p0 p1 p2 p3 shell d0 d1 d2 d3 n0 n1 n2 n3 side kerb work'
    a=np.rec.fromarrays(np.array(out).T,names=names.split());ang=np.unwrap(a.roll)
    def hit(x):
        v=np.flatnonzero(x>500)
        return [round(v[0]/5,1),round(v[-1]/5,1)] if len(v) else []
    data=dict(rest_lengths=slack.tolist(),pulse=pulse,side=hit(a.side),trip=hit(a.kerb),roof=hit(a.n0+a.n1+a.n2+a.n3),roll=np.round(np.degrees(ang[[90,125,150,180,200,225,275,-1]]),1).tolist(),door_mm=round(float(a.door[-1])*1000,1),roof_mm=np.round(np.array(out)[-1,34:38]*1000,1).tolist(),gap=np.round((a.by-a.y)[[200,275,350,475]],2).tolist(),speed=np.round(a.vy[[0,195,270,475]],2).tolist(),end_z=round(float(a.z[-1]),3))
    if save:
        E.mkdir(parents=True,exist_ok=True)
        (E/'model.xml').write_text(xml)
        for filename,header,rows in [('states',names,out),('contacts','tick id force peak x y z',patches),('yield','step side r0 r1 r2 r3 ds d0 d1 d2 d3',events)]:
            with (E/(filename+'.csv')).open('w') as fp:
                writer=csv.writer(fp,lineterminator='\n');writer.writerow(header.split());writer.writerows(rows)
        (E/'physics.json').write_text(json.dumps(data,indent=2)+'\n')
    return data
if __name__=='__main__':print(run(*map(float,sys.argv[1:]),save=True))
