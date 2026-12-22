"""Adversarial unit tests for the original decision function. Does not write any real gate."""
from pathlib import Path
import contextlib,io,json,sys,hashlib
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'g12'))
import observe as screen
from unittest.mock import patch
def check():
    ref=screen.read(D/'g10/evidence/motion-diagnosis.json')
    light=next(x['severity'] for x in ref['ranked_problems'] if x['code']=='light_appearance_distance')
    def probe(old='no_growth_detected',still=0,abrupt=1,lag=0.,roof=10.,better=True):
        # Simulated inputs deliberately grant every other check.
        rows={'jobs.json':{'a':{'output':'a'},'b':{'output':'b'}},
              'old-surface.json':{'candidate':{'sha256':'b','decision':old}},
              'repeat.json':dict(roof=1.,panel=1.),
              'decision.json':dict(candidate_for_visual_review=better),
              'b-diagnosis.json':dict(ranked_problems=[dict(code='light_appearance_distance',severity=light+lag)]),
              'motion-diagnosis.json':ref}
        media=dict(hashes=['a','b'],roof=roof,panel=100.,clock=[{},dict(still=still,abrupt=abrupt)])
        out={}
        with patch.object(screen,'read',lambda p:rows[p.name]),patch.object(screen,'pair',lambda p:media),patch.object(screen,'dump',lambda p,v:out.update({p.name:v})),contextlib.redirect_stdout(io.StringIO()):
            screen.screen('g15','a','b')
        gate=out['gate.json']
        assert not gate['permit_expansion']
        return dict(disposition=gate['disposition'],failed=gate['failed'])
    cases=dict(control={},missing={'old':'inconclusive'},growth={'old':'suspicious_growth'},
               sudden={'abrupt':2},stall={'still':1},style={'lag':5.},noise={'roof':1.25},no_gain={'better':False})
    data={k:probe(**v) for k,v in cases.items()}
    assert data['control']==dict(disposition='send_for_review',failed=[])
    for name,v in list(data.items())[1:]:
        assert v['disposition']=='reject' and len(v['failed'])==1,name
    assert data['missing']['failed']==data['growth']['failed']==['old_visible_and_stable']
    sha=hashlib.sha256(Path(screen.__file__).read_bytes()).hexdigest()
    (D/'g15/evidence/veto-tests.json').write_text(json.dumps(dict(kind='simulated diagnostics only',observer=sha,cases=data),indent=2)+'\n')
    print(len(data),'cases passed')
if __name__=='__main__':check()
