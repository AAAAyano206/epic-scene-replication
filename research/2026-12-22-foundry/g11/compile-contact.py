"""Compile an extra local attention term for uncovered roof edges. Do not execute paper text."""
import json,sys,hashlib
from pathlib import Path
import numpy as np
from survey import scan,D
sys.path.insert(0,str(D/'g9'))
from learn import inputs
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def geometry():
    uv,vis,_,history,load=inputs()
    topology=np.load(D/'geometry/target.npz')['edge']
    edge=np.load(D/'geometry/occlusion.npz')['edge_score']
    old=np.load(D/'g8/programs/anchor.attn.npz')
    assert not np.any((old['part']==2)&(old['stamp']>=38)&(old['stamp']<=47))
    rows=old['rows'].tolist()
    data={k:old[k] for k in old.files}
    rois=[];pair=[];gain=[];stamps=[]
    def cell(t,i,idx):
        x,y=np.floor((uv[i,idx]+[0,72])/32).astype(int)
        assert 0<=x<42 and 0<=y<24
        return int(t*1008+y*42+x)
    for t in range(32):
        i=int(round(t*3.4))
        if not 38<=i<=47:continue
        for k,(a,b) in enumerate(topology):
            if not (8<=a<22 and 8<=b<22):continue
            conf=min(vis[i,a],vis[i,b],edge[i,k])
            if conf<=.25:continue
            j,m=cell(t,i,a),cell(t,i,b)
            if j==m:continue
            # Local contrast statistics on the same frame, in the vicinity of this edge only.
            delta=max(0.,history[i,2]-history[max(i-3,0),2])
            for left,right in ((j,m),(m,j)):
                if left not in rows:
                    rows.append(left);stamps.append(i)
                pair.append((rows.index(left),right))
                gain.append([conf,load[i],min(1.,delta/.10)])
            rois.append([i,int(a),int(b),j,m,float(conf)])
    assert {r[0] for r in rois}=={41,44}
    before=len(old['rows'])
    data.update(rows=np.array(rows,dtype='i8'),part=np.r_[old['part'],np.full(len(stamps),2,dtype='i8')],
                stamp=np.r_[old['stamp'],np.array(stamps,dtype='i8')],
                strength=np.r_[old['strength'],np.zeros(len(stamps),dtype='f')],
                contact=np.array(pair,dtype='i8'),signals=np.array(gain,dtype='f'))
    return data,dict(edges=rois,previous_rows=before,additional_rows=len(stamps),
                     overlap_rows=len(set(p[0] for p in pair if p[0]<before)),counts_by_frame={str(i):sum(r[0]==i for r in rois) for i in (41,44)})
def formula(evidence,docs):
    scores=[{r['code']:r for r in row['ranked_problems']} for row in evidence]
    roof=[p['roof_contact_readability'] for p in scores]
    miss=float(np.mean([1-p['metrics']['coverage'] for p in roof]))
    variation=np.ptp([m['severity'] for m in roof])
    source=any(x.get('available') and x['counts']['self-similarity']>0 for x in docs['technical_reading'])
    # Feedback selects a nonlinear penalty; source terms only select reviewed numeric operations.
    loss='(sim-target).clamp(-.45,.45)' if source else 'sim.clamp(min=0.,max=.4)'
    if miss>.50:loss='torch.tanh(3.0*'+loss+')*.33'
    rate=float(np.clip(.60+.32*miss-.013*variation,.25,.85))
    term=(D/'g11/contact.txt').read_text().replace('LOSS_EXPR',loss).replace('GAIN_COEFF',f'{rate:.6f}')
    template=(D/'g8/programs/anchor.py').read_text()
    assert template.count('    return r,')==1
    code=template.replace('    return r,',term+'    return r,')
    compile(code,'adaptive_contact','exec')
    return code,dict(missing=miss,variation=float(variation),reference_enabled=source,expression=loss,rate=rate)
def compile_run(dest,cache,trial):
    sources=[('g8','anchor'),('g9','learned'),('g10','motion')]
    if trial:sources=[('g6','memory'),('g7','adapt'),('g4','base')]
    evidence=[]
    for stage,n in sources:
        ev=D/stage/'evidence'
        item=read(ev/(n+'-diagnosis.json'))
        jobs=read(ev/'jobs.json')
        assert item['media']['sha256']==sha(D/stage/'outputs'/(n+'.mp4'))==jobs[n]['output']
        assert jobs[n]['steps']==14 and jobs[n]['seed']==9652242
        evidence.append(item)
    docs=scan(evidence[-1],cache)
    assert len(docs['ranked'])>0
    data,ge=geometry()
    code,recipe=formula(evidence,docs)
    dest.mkdir(exist_ok=True,parents=True)
    (dest/'evolve.py').write_text(code)
    np.savez_compressed(dest/'evolve.attn.npz',**data)
    save(dest/'sources.json',docs)
    save(dest/'contact.json',dict(trial=trial,inputs=[x['media']['sha256'] for x in evidence],
        geometry=ge,recipe=recipe,program=sha(dest/'evolve.py'),state=sha(dest/'evolve.attn.npz')))
    print(ge['additional_rows'],ge['overlap_rows'],ge['counts_by_frame'],recipe)
if __name__=='__main__':compile_run(Path(sys.argv[1]),Path(sys.argv[2]),'--trial' in sys.argv)
