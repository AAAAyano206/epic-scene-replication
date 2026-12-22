"""Secondary abrasion cues in world space. Only contacts on the deformed roof can emit."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,json
from guide import d,soft,load,s,o
sys.path.insert(0,str(d/'dynamics'))
cv.setNumThreads(1)
def unit(v):return v/np.linalg.norm(v)
def run():
    import solve
    root=d.parents[1];solve.RUNTIME=root/'.runtime/bearing-verify'
    solve.RUNTIME.mkdir(exist_ok=True)
    shell=solve.Shell(capture_world=True);world=solve.base_world()
    cache=root/('.runtime/bearing-'+s.name)
    field=np.load(cache/'buckle-feedback.npz')['offset'].astype('f')
    state=np.load(cache/'structure-feedback.npz')['state']
    motion=np.load(s/'motion.npz');pos=motion['position_m'];rot=motion['rotation']
    world['pos'][solve.HIT:solve.HIT+480,3]=pos
    world['rot'][solve.HIT:solve.HIT+480,3]=rot
    speed=np.linalg.norm(np.gradient(pos[:,:2],axis=0),axis=1)*120
    camera=np.load(root/'.runtime/rivet/camera.npz')
    eye,aim,lens=[camera[k][solve.HIT:solve.HIT+480] for k in ('eye','aim','lens')]
    def proj(f,points):
        forward=unit(aim[f]-eye[f]);side=unit(np.cross(forward,[0.,0.,1.]))
        up=np.cross(side,forward)
        p=points-eye[f]
        return p @ np.stack((side,-up),axis=1)*(1344*lens[f]/36./np.maximum(.1,p@forward))[:,None]+[672,312]
    ids=load('ids',o)
    rng=np.random.default_rng(9652242)
    sparks=[];paths=[];emissions=[];last=None
    heat=np.zeros((96,624,1344),np.uint8);scratch=np.zeros_like(heat)
    for f in range(199,480):
        points=shell.evaluate(f,field[f],state[f],world)[shell.top_paint]
        min_z=points[:,2].min()
        if min_z<=.0067:
            patch=points[points[:,2]<min_z+.004]
            origin=patch[patch[:,1].argmin()].copy();origin[2]=0.
            if last is not None and np.linalg.norm(last-origin)<.33:paths.append((f,last,origin))
            last=origin
            count=rng.poisson(.155*speed[f])
            for start in patch[rng.integers(0,len(patch),size=count)]:
                # Random launch directions, reduced travel speed as metal separates from the roof.
                v=np.array([rng.normal(0,1.35),speed[f]*rng.uniform(-.29,.25),rng.uniform(.2,1.45)])
                sparks.append((start.copy(),v,0,rng.uniform(.13,.38)))
            emissions.append([f,float(min_z),float(speed[f]),count,*map(float,origin)])
        else:last=None
        fresh=[]
        for x,v,age,life in sparks:
            if age/120>=life:continue
            v[2]-=9.81/120
            v*=.982;x+=v/120
            if x[2]<0:
                x[2]=0.;v[2]*=-.28;v[:2]*=.65
            fresh.append((x,v,age+1,life))
        sparks=fresh
        if f%5:continue
        n=f//5
        if sparks:
            p=np.stack([x for x,v,age,life in sparks])
            v=np.stack([v for x,v,age,life in sparks])
            uv=proj(f,p);trail=proj(f-1,p-v/120)
            for a,b,(_,_,age,life) in zip(uv,trail,sparks):
                gain=max(0.,1.-age/(life*120))**1.2
                cv.line(heat[n],tuple(np.rint(a).astype(int)),tuple(np.rint(b).astype(int)),int(247*gain),1,cv.LINE_AA)
        if paths:
            lines=proj(f,np.array([line[1:] for line in paths]).reshape(-1,3)).reshape(-1,2,2)
            for (k,_,_),uv in zip(paths,lines):
                cv.line(scratch[n],*np.rint(uv).astype(int),int(185*np.exp((k-f)/125)),2,cv.LINE_AA)
        for img in (heat[n],scratch[n]):img[ids[n]!=5]=0
    shell.context.release()
    np.savez_compressed(o/'scour.npz',heat=heat,scratch=scratch)
    np.savetxt(d/('evidence/abrasion-'+s.name+'.tsv'),emissions,fmt=['%d','%.7f','%.4f','%d','%.5f','%.5f','%.5f'],delimiter='\t',header='tick\tgap_m\tspeed_m_s\tcount\tx_m\ty_m\tz_m',comments='')
    print(len(emissions),sum(row[3] for row in emissions),np.count_nonzero(heat),np.count_nonzero(scratch))
def add(frame,heat,scratch):
    # Occlude the emissive core on non-road pixels. Only scatter may leak across a silhouette.
    core=heat.astype('f')/255.
    light=core+soft(core,1.15)*.65+soft(core,3.8)*.73
    return frame+light[:,:,None]*np.array([50,163,255],dtype='f')-soft(scratch,.68)[:,:,None]*.052
if __name__=='__main__':run()
