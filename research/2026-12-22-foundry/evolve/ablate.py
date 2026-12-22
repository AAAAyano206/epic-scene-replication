"""Post hoc dependency tests only. Never sends a job or changes the accepted generator."""
from pathlib import Path
import json,tempfile,contextlib,io
import numpy as np
import synthesize as model
from fields import D


def main():
    read=lambda f:json.loads(f.read_text())
    evidence=D/'g5/evidence'
    evidence.mkdir(exist_ok=True)
    prior=D/'g4/programs/geo.json'
    original=D/'g5/programs/revise.json'
    tests={}
    sources={'g3':(D/'judge/g3.json',D/'g4/programs/g30s-flow.npz'),
             'g4':(D/'g4/evidence/geo-diagnosis.json',D/'g5/programs/geo-flow.npz'),
             'base':(D/'g4/evidence/base-diagnosis.json',None)}
    cases={'replay':('g4','g4'),'change_diagnosis_only':('base','g4'),
           'change_motion_only':('g4','g3'),'replay_prior_data':('g3','g3')}
    try:
        for label,(diagnosis,flow) in cases.items():
            with tempfile.TemporaryDirectory() as folder:
                model.D=Path(folder)
                with contextlib.redirect_stdout(io.StringIO()):
                    model.make('test','probe',sources[diagnosis][0],sources[flow][1],prior)
                p=model.D/'test/programs'
                rec=read(p/'probe.json')
                with np.load(p/'probe.field.npz') as z:
                    assert np.abs(z['error'][z['trust'][...,0]==0]).max()==0
                tests[label]={'diagnosis':diagnosis,'flow':flow,'expression_sha':rec['expression'],
                             'field_sha':rec['field'],'terms':rec['terms'],
                             'same_equation':rec['expression']==read(original)['expression'],
                             'same_term_set':sorted(rec['terms'])==sorted(read(original)['terms'])}
    finally:
        model.D=D
    assert tests['replay']['same_equation']
    assert tests['replay']['field_sha']==read(original)['field']
    (evidence/'ablation.json').write_text(json.dumps(tests,indent=2)+'\n')
    for name,row in tests.items():print(name,row['same_equation'],row['same_term_set'])
if __name__=='__main__':main()
