"""Summarize independent jobs, including identical replays. Never grade from a compilation."""
from pathlib import Path
from hashlib import file_digest
import json
D=Path(__file__).resolve().parents[1]
def read(path):
    return json.loads(path.read_text())
def sha(p):
    with p.open('rb') as stream:
        return file_digest(stream,'sha256').hexdigest()
def collect():
    batch={};runs={};digests=set()
    for n in range(12,16):
        stage='g'+str(n);e=D/stage/'evidence'
        gate=read(e/'gate.json');jobs=read(e/'jobs.json')
        signal=read(e/'signal.json')
        assert not gate['permit_expansion'] and gate['stage']==stage
        for i,key in enumerate(('parent','child')):
            name=gate[key];row=jobs[name]
            assert row['job'] not in runs and not row['reused'] and row['steps']==14
            assert sha(e.parent/'outputs'/(name+'.mp4'))==row['output']==signal['hashes'][i]
            runs[row['job']]=row
            digests.add(row['output'])
        old=read(e/'old-surface.json')['candidate']
        assert old['sha256']==jobs[gate['child']]['output']
        batch[stage]=dict(parent=gate['parent'],candidate=gate['child'],seed=jobs[gate['child']]['seed'],
            disposition=gate['disposition'],failed=gate['failed'],severity=gate['severity'],
            clock=signal['clock'][1],pair_edge=signal['edge'],old_usable=old['usable_comparisons'],
            old_result=old['decision'],value_edits=len(jobs[gate['child']]['internal']))
    assert len(runs)==8
    stats=dict(jobs=len(runs),unique_encoded_shots=len(digests),seconds=sum(r['elapsed'] for r in runs.values()),
        mux_errors=sum(r['client']!=0 for r in runs.values()),screen_rejects=sum(r['disposition']=='reject' for r in batch.values()),
        review_seconds=len(runs)*4,raw_frames=len(runs)*107,stages=batch)
    (D/'g15/evidence/recap.json').write_text(json.dumps(stats,indent=2)+'\n')
    print({k:v for k,v in stats.items() if k!='stages'})
if __name__=='__main__':collect()
