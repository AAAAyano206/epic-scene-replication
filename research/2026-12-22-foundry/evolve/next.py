"""Run only after both parent streams exist. Freeze feedback, synthesize code and check bounds."""
import sys,hashlib,json
import numpy as np
from pathlib import Path
from fields import D
from brief import brief
from synthesize import make,sha
from subprocess import run

def inspect(job):
    g=D/'g4'
    ev=g/'evidence'
    read=lambda f:json.loads(f.read_text())
    x=read(ev/f'{job}-diagnosis.json')
    h=sha(g/'outputs'/f'{job}.mp4')
    assert h==x['media']['sha256']==read(ev/f'{job}-flow.json')['source_hash']
    assert read(ev/f'{job}-settings.json')['seed']==9652242
    log=[json.loads(line) for line in (ev/f'{job}.ndjson').read_text().splitlines()]
    assert len([r for r in log if r['event']=='guide'])==14
    if job=='geo':
        entry,=[r for r in log if r['event']=='geometry']
        assert entry['expr_sha256']==sha(g/'programs/geo.expr')
    return x

def main(flow):
    a,b=inspect('base'),inspect('geo')
    before=D/'g4/evidence/base-diagnosis.json';after=D/'g4/evidence/geo-diagnosis.json'
    assert sha(flow)==json.loads((D/'g4/evidence/geo-probe.json').read_text())['flow_sha256']
    out=D/'g5/programs';out.mkdir(parents=True,exist_ok=True)
    run([sys.executable,str(D/'judge/compare.py'),str(before),str(after),str(out/'input-comparison.json')],check=True)
    brief(after,out/'brief.json')
    if b['disposition']!='fail':
        raise RuntimeError('No automatic rejection. Review this take before revising.')
    make('g5','revise',after,flow,D/'g4/programs/geo.json')
    assert sha(out/'revise.expr')!=sha(D/'g4/programs/geo.expr')
    with np.load(out/'revise.field.npz') as data:
        zero=data['trust'][...,0]==0
        assert np.isfinite(data['error']).all() and np.abs(data['error'][zero]).max()==0
        assert data['trust'].max()>0 and data['structure'].max()>0
    changes=dict(previous_sha=sha(D/'g4/programs/geo.expr'),child_sha=sha(out/'revise.expr'),
                 measured_video=b['media']['sha256'],top_priority=b['ranked_problems'][0]['code'],
                 module_sha=sha(D/'evolve/revise.py'),interface_sha=sha(D/'worker/transport.py'),
                 inherited_geometry_sha=sha(D/'geometry/target.npz'),visibility_sha=sha(D/'geometry/occlusion.npz'),
                 frozen_judge=sha(D/'judge/diagnose.py'),untrusted_error_peak=0)
    (out/'transition.json').write_text(json.dumps(changes,indent=2)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]))
