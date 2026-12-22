"""Counterfactual: restrict local plastic displacement after f217. Record the reaction needed."""
from pathlib import Path
import sys,numpy as np,json
d=Path(__file__).resolve().parents[1];root=d.parents[1]
sys.path.insert(0,str(d/'dynamics'))
import solve
def run():
    solve.RUNTIME=root/'.runtime/bearing-verify'
    shell=solve.Shell();world=solve.base_world()
    motion=np.load(d/'seat/motion.npz');pos=motion['position_m'].astype(float);rot=motion['rotation']
    seat=np.loadtxt(d/'seat/contact-final.tsv',skiprows=1)
    raw=np.load(root/'.runtime/bearing-seat/buckle-feedback.npz')['offset'].astype('f')
    state=np.load(root/'.runtime/bearing-seat/structure-feedback.npz')['state']
    z,y=np.meshgrid(-.75+.1*np.arange(18),-2.55+.1*np.arange(52),indexing='ij')
    upper=np.broadcast_to(((z>=.25)&(y>=-1.95)&(y<=1.2))[:,:,None],raw.shape[1:4])
    rows=[]
    def run_case(limit):
        prev=raw[217,upper];s=state[217];last=shell.evaluate(217,raw[217],s,world)[shell.top_paint]
        for f in range(218,258):
            current_z=pos[f,2]-seat[f,4]
            def eval_at(alpha):
                field=raw[f].copy();u=field[upper]=prev+alpha*(raw[f,upper]-prev)
                v=s+alpha*(state[f]-s)
                verts=shell.evaluate(f,field,v,world)
                roof=verts[shell.top_paint]
                gap=(roof@rot[f,2]).min()+current_z
                residual=max(0.,.0015-((verts[shell.solid]@rot[f,2]).min()+current_z))
                return float(np.linalg.norm(roof-last,axis=1).max()),float(gap),float(residual),roof,u,v
            step0,free,_,_,_,_=eval_at(0.)
            hi=1. if free<=.0015 else 0.
            lo=0.
            if hi and eval_at(hi)[0]>limit:
                for i in range(8):
                    mid=(lo+hi)*.5
                    if eval_at(mid)[0] <= limit:lo=mid
                    else:hi=mid
                hi=lo
            step,gap,support,last,prev,s=eval_at(hi)
            rows.append([limit,f,free,hi,step,support,gap+support])
    for cap in [.02,.04,.06,.12]:run_case(cap)
    shell.context.release()
    np.savetxt(d/'evidence/rate.tsv',rows,delimiter='\t',fmt='%.8f',header='limit_m\ttick\tfree_gap_m\talpha\tstep_m\tsupport_m\tgap_m',comments='')
    a=np.array(rows);out=[]
    for limit in np.unique(a[:,0]):
        b=a[a[:,0]==limit];out.append({'step_cap_mm':int(limit*1000),'f218_free_gap_mm':round(1000*b[0,2],3),'peak_displacement_mm':round(1000*b[:,4].max(),3),'peak_support_mm':round(1000*b[:,5].max(),3),'max_support_change_mm':round(1000*abs(np.diff(b[:,5],prepend=0)).max(),3),'max_gap_mm':round(1000*b[:,6].max(),3)})
    print(out)
    (d/'evidence/rate.json').write_text(json.dumps(out,indent=2)+'\n')
if __name__=='__main__':run()
