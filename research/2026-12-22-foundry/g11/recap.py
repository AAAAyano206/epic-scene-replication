"""Batch accounting, common landmark support and timing coverage after blind review."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'worker'))
from measure import flow_at
def read(p):return json.loads(p.read_text())
def sha(p):
    with p.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def aggregate(flow_dir):
    root=D/'g11/evidence'
    all_jobs={};series={};passes=[];totals={};flow={}
    for stage,p,c in [('g8','ref8','anchor'),('g9','anchor','learned'),('g10','ref8','motion'),('g11','ref11','evolve')]:
        ev=D/stage/'evidence'
        jobs=read(ev/'jobs.json')
        if read(ev/'decision.json')['candidate_for_visual_review']:passes.append(stage)
        for k in (p,c):
            j=jobs[k]
            assert j['output']==sha(D/stage/'outputs'/(k+'.mp4'))
            if j['reused']:
                assert j['output']==all_jobs[j['job']]['output']
                continue
            assert j['job'] not in all_jobs
            all_jobs[j['job']]=dict(name=k,stage=stage,elapsed=j['elapsed'],output=j['output'],client=j['client'])
            path=flow_dir/(k+'-flow.npz')
            assert read(ev/(k+'-probe.json'))['flow_sha256']==sha(path)
            flow[k]=path
        totals[stage]=dict(guide=jobs[c]['guide'],hooks=len(jobs[c]['internal']),
                         severity={r['code']:r['severity'] for r in read(ev/(c+'-diagnosis.json'))['ranked_problems']})
    assert len(all_jobs)==6
    # Same initial points for every take. Passing is not proof of physical identity.
    xy=np.mgrid[354:505:5,324:391:5].reshape(2,-1).T.astype('f')
    keep=np.ones(len(xy),bool)
    for n,file in flow.items():
        uv=xy.copy();series[n]=[]
        v=np.load(file)['grid'].astype('f')/32
        for i in range(40,55):
            forward=flow_at(v[i,0],uv);uv+=forward
            err=np.linalg.norm(flow_at(v[i,1],uv)+forward,axis=1)
            keep&=(err<2.5)&(uv[:,0]>0)&(uv[:,0]<1344)&(uv[:,1]>0)&(uv[:,1]<624)
            series[n].append(uv.copy())
        del v
    assert int(keep.sum())>=12
    x=np.c_[xy[keep],np.ones(keep.sum())]
    resid={}
    for n,seq in series.items():
        q=[]
        for uv in seq:
            y=uv[keep];fit=x @ np.linalg.lstsq(x,y,rcond=None)[0]
            q.append(np.percentile(np.linalg.norm(y-fit,axis=1),90))
        resid[n]=float(np.median(q))
    z=np.load(D/'g11/programs/evolve.attn.npz')
    early=list(range(31,39))
    added=sorted(set(int(t) for t in z['stamp'][z['contact'][:,0]]))
    vals=list(all_jobs.values())
    result=dict(jobs=all_jobs,metrics=totals,screened=passes,
        task_seconds=sum(j['elapsed'] for j in vals),packaging_errors=sum(j['client']!=0 for j in vals),
        unique_exports=len(set(j['output'] for j in vals)),sampled_seconds=len(vals)*4,
        common=dict(count=int(keep.sum()),total=len(xy),median_p90=resid),
        timing=dict(visual_window=early,local_term_stamps=added,direct_overlap=sorted(set(early)&set(added))))
    (root/'recap.json').write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k not in ('jobs','metrics')})
if __name__=='__main__':aggregate(Path(sys.argv[1]))
