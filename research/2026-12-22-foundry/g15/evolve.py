"""Feedback -> reviewed primitive library -> sparse regression -> actual H3 value program.
No imported paper code. The regression estimates intervention observability, never aesthetic quality.
"""
import sys,json,hashlib,itertools,runpy,copy,ast
import numpy as np
from pathlib import Path
from research import investigate,D
sys.path[:0]=[str(D/'g12'),str(D/'g13')]
from condition import build,conf
from residual import History
HERE=D/'g15'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,state):p.write_text(json.dumps(state,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def reliable(r):
    return r['usable'] and r['inlier_fraction']>=.50 and r['excluded_fraction']<=.58

def support(surface,diag):
    # Missing or occluded observations cannot be used as proof of damage.
    valid={r['frame']:float(reliable(r)) for r in surface['comparisons']}
    assert sum(valid.values())==surface['usable_comparisons']
    valid[31]=1.
    rear=next(q for q in diag['ranked_problems'] if q['code']=='rear_identity_continuity')
    tracked={r['frame']:r['coverage'] for r in rear['metrics']['series']}
    valid.update({i:tracked.get(i,0.) for i in range(39,55)})
    return valid

def records():
    runs=[]
    for g in ('g12','g13','g14'):
        ev=D/g/'evidence'
        gate=read(ev/'gate.json');signal=read(ev/'signal.json')
        jobs=read(ev/'jobs.json')
        for i,n in enumerate([gate['parent'],gate['child']]):
            assert sha(D/g/'outputs'/(n+'.mp4'))==signal['hashes'][i]==jobs[n]['output']
            assert jobs[n]['seed']==9652242 and jobs[n]['steps']==14
        assert gate['disposition']==('reject' if gate['failed'] else 'send_for_review')
        surface=read(ev/'old-surface.json')['candidate']
        assert surface['sha256']==jobs[gate['child']]['output']
        diag=read(ev/(gate['child']+'-diagnosis.json'))
        assert diag['media']['sha256']==surface['sha256']
        runs.append(dict(stage=g,support=support(surface,diag),gate=gate,signal=signal,repeat=read(ev/'repeat.json'),surface=surface))
    return runs
def feedback(runs,docs):
    # Use local measured signal above repeated-shot variation. An intervention can be large but harmful.
    flags=set(v for doc in docs['screened'] for v in doc['terms'])
    sparse='sparse' in flags and 'attention' in flags
    temporal='memory' in flags or 'temporal' in flags
    locality='locality' in flags and 'correspondence' in flags
    h=np.load(D/'g13/programs/history.npz')
    labels=[];groups=[];design=[]
    for group,row in enumerate(runs):
        for i in range(31,55):
            target='panel' if i<=38 else 'roof'
            v=row['signal']['frames'][i][target]
            # Controls at the same timestamp for all historical repeats. Keep the worst noise.
            noise=max(.0001,max(r['repeat']['frames'][i][target] for r in runs))
            deficit=float(np.clip((1.25*noise-v)/max(1.25*noise,.1),0,1))
            # Above the repeat floor, condition memory on actual tracking support.
            # Low support reduces feature borrowing at runtime, not the acceptance bar.
            labels.append(max(deficit,1.-row['support'][i]))
            groups.append(group)
            design.append([1.,float(i<=38),float(h['load'][i,4]),float(h['plastic'][i,4]),
                           float(conf[i].mean()),float(row['gate']['severity']['rear_identity_continuity']/100),
                           float(h['freeze'][i,3])*float(conf[i,3].mean())])
    x=np.array(design);y=np.array(labels);g=np.array(groups)
    def fit(m,ids):
        a=x[m][:,ids];return np.linalg.solve(a.T @ a+.08*np.eye(len(ids)),a.T @ y[m])
    scores=[]
    cols=list(range(1,7)) if temporal else [1,2,3,4]
    for size in range(0,4):
        for subset in itertools.combinations(cols,size):
            ids=(0,*subset);err=[]
            for test in range(3):
                m=g==test
                pred=x[m][:,ids] @ fit(~m,ids)
                err.append(float(np.abs(pred-y[m]).mean()))
            scores.append((float(np.mean(err))+.0015*size,ids,err))
    loss,ids,fold=min(scores)
    co=fit(g>=0,ids)
    # Encode the learned formula in a small tensor expression with a fixed, read-only namespace.
    terms=['1.0','early','pressure','plastic','visibility','risk','old']
    expr='+'.join('('+format(v,'.7f')+'*'+terms[k]+')' for k,v in zip(ids,co))
    panel=float(np.mean(y[x[:,1]>0]));late=float(np.mean(y[x[:,1]==0]))
    denied=[v['stage'] for v in runs if v['gate']['disposition']=='reject']
    # Fresh candidate, no automatic promotion. A failed phase disables reuse of that phase's strength.
    risk=float(np.mean([v['gate']['severity']['rear_identity_continuity'] for v in runs])/100)
    fail=float(len(denied)/3)
    amount=float(np.clip(.88+panel*1.60-.23*fail,.6,2.35))
    pressure=float(np.clip(.78+.66*late-.20*fail,.48,1.02))
    if not runs[1]['gate']['checks']['smooth']:pressure*=.55
    # Soft per-head selection; if sparse correspondence receives literature support, drop weak heads.
    selection='torch.where(sim>sim.median(dim=1,keepdim=True).values,agreement,agreement*.10)' if sparse else 'agreement'
    memory='(b-a*sim)' if temporal else 'torch.zeros_like(a)'
    local='(c-a*cross)*torch.relu(cross-sim+.18)' if locality else '(c-a*cross)*torch.relu(cross)'
    code=(HERE/'program.txt').read_text()
    for name,v in [('REGRESS',expr),('SELECT',selection),('MEMORY',memory),('LOCAL',local),
               ('RISK',format(risk,'.7f')),('GAIN',format(.29+.20*panel+.09*fail,'.7f'))]:code=code.replace(name,v)
    ast.parse(code)
    return code,dict(denied=denied,flags=dict(sparse=sparse,temporal=temporal,locality=locality),
        columns=terms,observations=len(y),fits=len(scores),winning_terms=[terms[i] for i in ids],
        expression=expr,objective=loss,fold_mae=fold,constant_fold_mae=scores[0][2],deficit_early=panel,
        deficit_late=late,detail_gain=amount,pressure_gain=pressure,risk=risk,program=hashlib.sha256(code.encode()).hexdigest())
def run(cache):
    rows=records();dest=HERE/'programs';e=HERE/'evidence'
    latest=read(D/'g14/evidence/values-diagnosis.json')
    docs=investigate(latest,cache)
    assert docs['ranked']
    code,recipe=feedback(rows,docs)
    save(dest/'sources.json',docs)
    # Negative controls: remove the failure signal, and remove the research vocabulary.
    alt=copy.deepcopy(rows)
    for r in alt:
        for v in r['signal']['frames']:
            for k in ('panel','roof'):
                if k in v:v[k]=0.
    _,no_meas=feedback(alt,docs);_,no_docs=feedback(rows,dict(screened=[]))
    assert len({v['program'] for v in [recipe,no_meas,no_docs]})==3
    save(e/'ablation.json',dict(actual=recipe,zero_signal=no_meas,no_research=no_docs,
        tracked_support={r['stage']:r['support'] for r in rows}))
    (dest/'revise.py').write_text(code)
    bind=runpy.run_path(str(D/'g14/map-values.py'))['generate']
    bind(dest,'revise',memory=.86+.14*recipe['deficit_early'],anti=.10)
    out=dest/'revise.attn.npz'
    with np.load(out) as z:extra={k:z[k] for k in z.files}
    t=extra['stamp'];h=np.load(D/'g13/programs/history.npz')
    # A failed old-damage fit must not ask the model to hallucinate a new dent.
    # Require support on all historical candidates for the target and source.
    coverage={31:3}
    for v in rows:
        for r in v['surface']['comparisons']:
            coverage[r['frame']]=coverage.get(r['frame'],0)+int(reliable(r))
    allow=(extra['part']!=3)|np.array([coverage.get(int(i),0)==3 and coverage.get(int(j),0)==3
             for i,j in zip(t,extra['source'])])
    extra['allow']=allow
    recipe['old_support']=coverage
    recipe['skipped_old_rows']=int((~allow).sum())
    extra.update(pressure=h['load'][t,4],plastic=h['plastic'][t,4],visibility=conf[t].mean((1,2)),
                 old=h['freeze'][t,3]*conf[t,3].mean(1))
    np.savez_compressed(out,**extra)
    linked=read(dest/'revise-map.json');linked['sha']=sha(out);save(dest/'revise-map.json',linked)
    build('g15','revise',History(press=recipe['pressure_gain'],memory=.48),amount=recipe['detail_gain'])
    save(dest/'recipe.json',dict(**recipe,inputs=[r['signal']['hashes'] for r in rows],
        measurements=[sha(D/r['stage']/'evidence/signal.json') for r in rows]))
    print(recipe)
if __name__=='__main__':run(Path(sys.argv[1]))
