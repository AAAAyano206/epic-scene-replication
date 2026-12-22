"""Replay the stored float16 lattice through the actual vertex shader at every tick."""
from pathlib import Path
import numpy as np,sys,json,hashlib
d=Path(__file__).resolve().parents[1];root=d.parents[1]
sys.path.insert(0,str(d/'dynamics'))
import solve,os
variant="refit" if os.getenv("BEARING_REFIT")=="1" else "seat"
def run():
    solve.RUNTIME=root/'.runtime/bearing-verify'
    solve.RUNTIME.mkdir(exist_ok=True)
    shell=solve.Shell();world=solve.base_world()
    data=root/('.runtime/bearing-'+variant);s=d/variant;e=d/'evidence'
    spec=json.loads((s/'solve.json').read_text())
    for key,path in [('cache',data/'buckle-feedback.npz'),('structure',data/'structure-feedback.npz'),('motion',s/'motion.npz')]:
        assert hashlib.sha256(path.read_bytes()).hexdigest()==spec[key+'_sha256']
    field=np.load(data/'buckle-feedback.npz')['offset'].astype('f')
    state=np.load(data/'structure-feedback.npz')['state']
    pose=np.load(s/'motion.npz');rot=pose['rotation'];pos=pose['position_m']
    rows=[];prev=None
    for f in range(81,480):
        p=shell.evaluate(f,field[f],state[f],world)
        door=p[shell.left];roof=p[shell.top_paint]
        z=roof@rot[f,2]+pos[f,2]
        if f==81:initial=door.copy()
        dis=np.linalg.norm(door-initial,axis=1)
        step=0 if prev is None else np.max(np.linalg.norm(roof-prev,axis=1))
        rows.append((f,dis.max(),np.count_nonzero(dis>.001),z.min(),step))
        prev=roof
    shell.context.release()
    t=np.array(rows)
    np.savetxt(e/('surface-'+variant+'.tsv'),t,delimiter='\t',fmt=['%d','%.8f','%d','%.8f','%.8f'],header='tick\tmax_door_drift_m\tvertices_over_1mm\tmin_roof_z_m\tmax_local_roof_step_m',comments='')
    slide=t[t[:,0]>=199]
    stats={'frames':len(rows),'sampled_left_vertices':int(shell.left.sum()),'left_max_mm':float(t[:,1].max()*1000),'left_max_tick':int(t[t[:,1].argmax(),0]),'left_over_1mm_max_count':int(t[:,2].max()),'ticks_199_479_roof_distance_mm_p0_p50_p95_p100':(np.percentile(slide[:,3],[0,50,95,100])*1000).round(4).tolist(),'roof_peak_step_mm_from_199':float(1000*slide[:,4].max()),'roof_peak_step_tick':int(slide[slide[:,4].argmax(),0]),'frame199_mm':float(slide[0,3]*1000),'cache_sha256':spec['cache_sha256']}
    (e/('surface-'+variant+'.json')).write_text(json.dumps(stats,indent=2)+'\n')
    print(stats)
if __name__=='__main__':run()
